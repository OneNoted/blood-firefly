from pathlib import Path
from struct import pack, unpack
from tempfile import TemporaryDirectory

from applications import check_panel
from pixels import LIFE, bits, evolve
from storage import header, shell, volume
from verify import ROOT, firefly


def encode(generation, files):
    directory = [0xF516, generation & 0xFFFF] + [0] * 61
    data = {}
    claimed = set()
    for name, sectors, words in files:
        assert len(sectors) == max(1, (len(words) + 63) // 64)
        assert sectors[1:] == sorted(sectors[1:])
        owner = sectors[0] // 2 - 1
        for offset, sector in enumerate(sectors):
            slot = sector // 2 - 1
            assert 0 <= slot < 7 and slot not in claimed
            claimed.add(slot)
            block = words[64 * offset:64 * offset + 64]
            if offset == 0:
                identity = list(name.encode("ascii").ljust(6, b"\0"))
                length = len(words)
            else:
                identity = [256 + owner, 0, 0, 0, 0, 0]
                length = len(block)
            entry = identity + [32768 * (sector % 2) + length, sum(block) % 65536]
            directory[2 + 8 * slot:10 + 8 * slot] = entry
            data[sector] = block
    return pack("<64H", *directory, -sum(directory) % 65536), data


def installed_life(folder):
    disk = folder / "glider.img"
    firefly("disk", "new", disk)
    words = [int(w, 16) for w in firefly("asm", LIFE).split()]
    code = [0xF1A0, len(words), *words]
    assert 256 < len(code) <= 320
    app = ("glide", [2, 4, 6, 8, 10], code)
    firefly("disk", "install", disk, "glide", LIFE)
    directory, sectors = encode(1, [app])
    assert disk.read_bytes() == volume(header(0, {}), directory, sectors)
    assert "slots=5/7" in firefly("disk", "check", disk)
    extracted = folder / "glider.ff"
    extracted.write_text(firefly("disk", "dis", disk, "glide"))
    assert [int(w, 16) for w in firefly("asm", extracted).split()] == words
    assert shell(disk, "cat glide") == "short"
    listing = firefly("os", "7000", "--ro", disk, "examples/os/directory.ff")
    assert listing.splitlines()[0] == "glide" and "result=0001" in listing
    rows = [64, 32, 224, 0, 0, 0, 0, 0]
    for step in range(5):
        check_panel(shell(disk, "run glide"), bits(rows))
        current, new = encode(step + 2, [app, ("life", [12 + step % 2], rows)])
        sectors.update(new)
        catalogs = (directory, current) if step % 2 else (current, directory)
        assert disk.read_bytes() == volume(*catalogs, sectors)
        directory = current
        rows = evolve(rows)
    snapshot = disk.read_bytes()
    assert firefly("shell", "--ro", disk, "run glide") == "exit 65530"
    firefly("disk", "install", disk, "copy", LIFE, expected=2)
    assert disk.read_bytes() == snapshot
    assert shell(disk, "rm glide", "ls") == "life 8"
    after, _ = encode(7, [("life", [12], sectors[12])])
    assert disk.read_bytes() == volume(directory, after, sectors)


def boundaries(folder):
    disk = folder / "limits.img"
    program = folder / "probe.ff"
    firefly("disk", "new", disk)
    catalogs = [header(0, {}), header(-1, {})]
    data = {}
    last = []
    for revision, size in enumerate([62, 63, 126, 127, 446, 445, 64, 2], start=1):
        words = [0x3001, 0x0100] + [size] * (size - 2)
        padding = f".fill {size - 2}, {size}\n" if size > 2 else ""
        program.write_text("addi r0, 1\nsvc 0\n" + padding)
        firefly("disk", "install", disk, "count", program)
        count = (size + 65) // 64
        last = [last[i] ^ 1 if i < len(last) else 2 + i * 2 for i in range(count)]
        catalogs[revision % 2], new = encode(revision, [("count", last, [0xF1A0, size, *words])])
        data.update(new)
        assert disk.read_bytes() == volume(*catalogs, data)
        assert shell(disk, "run count 41", "run count 65535") == "exit 42"
        if size == 446:
            assert shell(disk, "put message x", "put empty", "run count 65536") == "?\nfull\n?"
    original = disk.read_bytes()
    program.write_text("svc 0\n.fill 446, 0\n")
    firefly("disk", "install", disk, "count", program, expected=2)
    assert disk.read_bytes() == original


def fragmented(folder):
    disk = folder / "mixed.img"
    older = [0xF1A0, 127, 0x3001, 0x0100] + list(range(125))
    newer = [0xF1A0, 127, 0x3002, 0x0100] + list(reversed(range(125)))
    previous, first = encode(65535, [("test", [11, 2, 7], older)])
    current, second = encode(0, [("test", [10, 3, 6], newer)])
    original = volume(current, previous, first | second)
    disk.write_bytes(original)
    assert shell(disk, "ls", "run test 11") == "test 129\nexit 13"
    bad = bytearray(original)
    bad[6 * 128] ^= 16
    disk.write_bytes(bad)
    firefly("disk", "check", disk, expected=2)
    restored = folder / "restore.img"
    firefly("disk", "recover", disk, restored)
    backup, _ = encode(65534, [("test", [11, 2, 7], older)])
    assert restored.read_bytes() == volume(previous, backup, first)
    assert shell(restored, "run test 11") == "exit 12"
    assert disk.read_bytes() == bad
    for index, value in [(2, 262), (3, 1), (8, 32769), (24, 64), (40, 128)]:
        words = list(unpack("<1024H", original))
        words[index] = value
        words[63] = -sum(words[:63]) % 65536
        disk.write_bytes(pack("<1024H", *words))
        firefly("disk", "check", disk, expected=2)
        shell(disk, "run test", expected=2)


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        for case in (installed_life, boundaries, fragmented):
            case(Path(folder))
    print("Multi-sector files, mixed bank recovery, installs up to 446 words, guest launches and Life passed.")
