from os import read
from pathlib import Path
from select import select
from struct import pack, unpack
import subprocess
from tempfile import TemporaryDirectory

from verify import BINARY, ROOT, firefly


def header(generation, slots):
    words = [0xF516, generation & 0xFFFF] + [0] * 61
    for slot, (name, bank, data) in slots.items():
        key = list(name.encode("ascii").ljust(6, b"\0"))
        entry = key + [bank << 15 | len(data), sum(data) & 0xFFFF]
        words[2 + 8 * slot:10 + 8 * slot] = entry
    return pack("<64H", *words, -sum(words) & 0xFFFF)


def body(words):
    return pack(f"<{len(words)}H", *words).ljust(128, b"\0")


def volume(a, b, sectors):
    return a + b + b"".join(body(sectors.get(i, [])) for i in range(2, 16))


def shell(path, *commands, expected=0):
    return firefly("shell", "--disk", str(path), *commands, expected=expected)


def revisions(folder):
    disk = folder / "timeline.img"
    path = str(disk)
    firefly("disk", "new", path)
    initial = volume(header(0, {}), header(-1, {}), {})
    assert disk.read_bytes() == initial
    firefly("disk", "new", path, expected=2)
    assert disk.read_bytes() == initial
    first = b"north wind"
    second = b"second"
    third = b"x"
    assert shell(disk, "put a north wind", "put b second", "ls") == "a 10\nb 6"
    one = header(1, {0: ("a", 0, first)})
    two = header(2, {0: ("a", 0, first), 1: ("b", 0, second)})
    assert disk.read_bytes() == volume(two, one, {2: first, 4: second})
    assert shell(disk, "put a x", "rm b", "ls", "cat a") == "a 1\nx"
    three = header(3, {0: ("a", 1, third), 1: ("b", 0, second)})
    four = header(4, {0: ("a", 1, third)})
    reference = volume(four, three, {2: first, 3: third, 4: second})
    assert disk.read_bytes() == reference
    assert firefly("shell", "--ro", path, "put a new", "rm a", "cat a") == (
        "read only\nread only\nx"
    )
    debug = firefly(
        "debug-shell", "--disk", path, "line put a new", "line cat a",
        "mark", "go 20000", "drive", "uart", "restore", "drive",
    )
    assert "writes=2\nnew\n" in debug and debug.endswith("writes=0")
    assert disk.read_bytes() == reference


def foreign_media(folder):
    disk = folder / "foreign.img"
    data = [0, 0x8001, 0xFFFF, 10, 65] + [0x7842] * 59
    catalog = header(65535, {6: ("record", 1, data)})
    old = header(65534, {6: ("record", 0, [73])})
    reference = volume(catalog, old, {14: [73], 15: data})
    disk.write_bytes(reference)
    assert shell(disk, "ls", "cat record") == "record 64\n\\x00\\x01\\xff\nA" + "B" * 59
    assert disk.read_bytes() == reference
    assert shell(disk, "put record ok") == ""
    current = header(0, {6: ("record", 0, b"ok")})
    assert disk.read_bytes() == volume(catalog, current, {14: b"ok", 15: data})
    assert shell(disk, "cat record") == "ok"

    broken = bytearray(disk.read_bytes())
    broken[14 * 128] ^= 0x10
    disk.write_bytes(broken)
    recovered = folder / "recovered.img"
    path = str(disk)
    firefly("disk", "check", path, expected=2)
    shell(disk, "put a b", expected=2)
    firefly("disk", "recover", path, str(recovered))
    assert disk.read_bytes() == broken
    assert recovered.read_bytes() == volume(
        catalog, header(65534, {6: ("record", 1, data)}), {15: data}
    )
    firefly("disk", "recover", path, str(recovered), expected=2)
    broken[128] ^= 1
    disk.write_bytes(broken)
    assert firefly("disk", "check", path).startswith("degraded catalog=0 ")
    broken[0] ^= 1
    disk.write_bytes(broken)
    firefly("disk", "recover", path, str(recovered) + ".bad", expected=2)
    assert not Path(str(recovered) + ".bad").exists()
    for size in (0, 2047, 2049):
        disk.write_bytes(bytes(size))
        firefly("disk", "check", path, expected=2)
    link = folder / "alias"
    link.symlink_to(recovered)
    firefly("disk", "check", str(link), expected=2)


def boots(folder):
    disk = folder / "boots.img"
    path = str(disk)
    firefly("disk", "new", path)
    program = "examples/os/boots.ff"
    for count in range(1, 4):
        output = firefly("os", "10000", "--disk", path, program)
        assert output.splitlines()[0] == f"{count:04X}"
        words = unpack("<1024H", disk.read_bytes())
        assert words[(count % 2) * 64 + 1] == count
        assert words[(3 - count % 2) * 64] == count
    original = disk.read_bytes()
    trial = firefly("debug-os", "--disk", path, program, "--", "go", "drive")
    assert trial.endswith("writes=2")
    cycles = int(trial.split("halt cycle=")[1].split()[0])
    firefly("os", str(cycles - 1), "--disk", path, program, expected=3)
    assert disk.read_bytes() == original
    firefly("os", "10000", "--disk", path, program, "examples/os/bounds.ff", expected=1)
    assert disk.read_bytes() == original
    firefly("os", "10000", "--disk", path, program, "examples/os/hex.ff", expected=4)
    assert disk.read_bytes() == original
    lock = folder / "boots.img.firefly-lock"
    lock.write_text("held")
    shell(disk, "put a x", expected=2)
    assert lock.read_text() == "held" and disk.read_bytes() == original


def conflict(folder):
    disk = folder / "collision.img"
    firefly("disk", "new", str(disk))
    with subprocess.Popen(
        [BINARY, "run", "--", "shell", "--disk", str(disk)],
        cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ) as process:
        try:
            process.stdin.write(b"put a save\ncat a\n")
            process.stdin.flush()
            assert select([process.stdout], [], [], 5)[0]
            assert read(process.stdout.fileno(), 5) == b"save\n"
            changed = disk.read_bytes()[:-1] + b"\x80"
            disk.write_bytes(changed)
            _, err = process.communicate(b"exit\n", timeout=5)
            assert process.returncode == 2 and b"changed since boot" in err
            assert disk.read_bytes() == changed
            assert not Path(str(disk) + ".firefly-lock").exists()
        finally:
            if process.poll() is None:
                process.kill()


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        for case in (revisions, foreign_media, boots, conflict):
            case(Path(folder))
    print("Disk bytes, guest writes, recovery, failed shutdowns and stale writers passed.")
