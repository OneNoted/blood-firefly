import os
from pathlib import Path
from random import Random
from struct import pack
from subprocess import PIPE, Popen, run
from tempfile import TemporaryDirectory

from extents import encode
from storage import header, shell, volume
from verify import BINARY, ROOT, firefly


def binary(folder):
    disk = folder / "binary.img"
    source = folder / "input.bin"
    firefly("disk", "new", disk)
    name = 'a,;"$!'
    for size in (0, 1, 64, 65, 448):
        payload = bytes((n * 187 + 13) % 256 for n in range(size))
        source.write_bytes(payload)
        destination = folder / f"result{size}.bin"
        replace = ["--replace"] if size else []
        firefly("disk", "import", disk, name, source, *replace)
        firefly("disk", "export", disk, name, destination)
        assert destination.read_bytes() == payload
        before = disk.read_bytes()
        firefly("disk", "import", disk, name, source, expected=2)
        firefly("disk", "export", disk, name, destination, expected=2)
        assert disk.read_bytes() == before and destination.read_bytes() == payload
    for payload, flags in [(b"x" * 449, []), (b"abc", ["--words"]), (b"x" * 898, ["--words"])]:
        source.write_bytes(payload)
        firefly("disk", "import", disk, name, source, "--replace", *flags, expected=2)
        assert disk.read_bytes() == before
    link = folder / "alias"
    link.symlink_to(source)
    firefly("disk", "import", disk, name, link, "--replace", expected=2)
    firefly("disk", "export", disk, name, link, expected=2)
    assert source.read_bytes() == payload and disk.read_bytes() == before


def words(folder):
    disk = folder / "wide.img"
    source = folder / "wide.bin"
    result = folder / "wide.out"
    values = [(i * 1703) % 65536 for i in range(448)]
    values[:5] = [0, 255, 256, 0xA5C3, 65535]
    payload = pack("<448H", *values)
    source.write_bytes(payload)
    firefly("disk", "new", disk)
    firefly("disk", "import", disk, "raw", source, "--words")
    catalog, data = encode(1, [("raw", list(range(2, 16, 2)), values)])
    assert disk.read_bytes() == volume(header(0, {}), catalog, data)
    dump = firefly("disk", "dump", disk, "raw").splitlines()
    assert dump[0] == "raw words=448"
    for i, line in enumerate(dump[1:]):
        fields = line.split()
        assert int(fields[0], 16) == 8 * i
        assert [int(w, 16) for w in fields[1:9]] == values[i * 8:i * 8 + 8]
    firefly("disk", "export", disk, "raw", result, expected=2)
    assert not result.exists()
    firefly("disk", "export", disk, "raw", result, "--words")
    assert result.read_bytes() == payload


def document(before, instructions):
    lines = before.splitlines(keepends=True)
    cursor = len(lines)
    output = ""
    for cmd in instructions:
        if cmd == "t":
            cursor = 0
        elif cmd == "n":
            cursor = min(len(lines), cursor + 1)
        elif cmd == "-":
            del lines[cursor:cursor + 1]
        elif cmd.startswith("+"):
            lines.insert(cursor, cmd[1:] + "\n")
            cursor += 1
        elif cmd == "p":
            output += "".join(lines)
            cursor = len(lines)
    return "".join(lines), output


def editor(folder):
    disk = folder / "editor.img"
    firefly("disk", "new", disk)
    firefly("disk", "install", disk, "edit", "examples/wick/edit.wick")
    firefly("disk", "import", disk, "note", "examples/note.txt")
    wanted = (ROOT / "examples/note.txt").read_text()
    rng = Random(2831)
    for i in range(7):
        commands = ["t", *(["n"] * (i % 3)), "-", f"+day {i}", "+"]
        commands.extend(rng.choice(["n", "t", "-", "+hi", "p"]) for _ in range(5))
        wanted, output = document(wanted, commands)
        assert shell(disk, "run edit", "note", *commands, "x", "echo end") == (output + "end").strip()
        result = folder / f"note{i}"
        firefly("disk", "export", disk, "note", result)
        assert result.read_bytes() == wanted.encode()
    before = disk.read_bytes()
    assert shell(disk, "run edit", "note", "t", "-", "+discard", "q") == ""
    assert shell(disk, "run edit", "note", "+truncated") == ""
    assert shell(disk, "run edit", "note", "bad echo lost", "echo ok") == "exit 3\nok"
    assert shell(disk, "run edit", "abcdefg echo lost", "echo ok") == "exit 1\nok"
    assert shell(disk, "run edit", "note", "+" + "x" * 129, "echo safe") == "exit 2\nsafe"
    assert firefly("shell", "--ro", disk, "run edit", "note", "+row", "x") == "exit 65530"
    assert disk.read_bytes() == before
    assert shell(disk, "rm note", "run edit", "list", "+" + "x" * 127, "x", "ls") == (
        f"edit {len(firefly('asm', 'examples/wick/edit.wick').split()) + 2}\nlist 128"
    )
    before = disk.read_bytes()
    assert shell(disk, "run edit", "list", "+", "echo kept") == "exit 2\nkept"
    assert disk.read_bytes() == before
    assert shell(disk, "run edit", "list", "t", "-", "+first", "x") == ""
    command = [BINARY, "run", "--", "shell", "--disk", disk]
    result = run(command, input=b"run edit\r\nlist\r\n\r\n+last\r\np\r\nx\r\nexit\r\n",
                 cwd=ROOT, timeout=10, capture_output=True)
    assert result.returncode == 0 and result.stdout == b"first\nlast\n", result
    assert shell(disk, "cat list") == "first\nlast"
    values = folder / "raw.bin"
    values.write_bytes(pack("<H", 256))
    firefly("disk", "import", disk, "raw", values, "--words")
    before = disk.read_bytes()
    assert shell(disk, "run edit", "raw") == "exit 1"
    assert shell(disk, "run edit", "raw", "") == "exit 4"
    assert disk.read_bytes() == before


def interactive(folder):
    if os.name != "posix":
        return
    from select import select
    from tty import setraw

    disk = folder / "tty.img"
    firefly("disk", "new", disk)
    firefly("disk", "install", disk, "edit", "examples/wick/edit.wick")
    master, slave = os.openpty()
    try:
        setraw(slave)
        with Popen([BINARY, "run", "--", "shell", "--disk", disk], cwd=ROOT,
                   stdin=slave, stdout=PIPE, stderr=PIPE) as process:
            try:
                for command, expected in (
                    (b"", b"firefly> "),
                    (b"run edit\n", b"pid 3> "),
                    (b"note\n", b"pid 3> "),
                    (b"+hello\n", b"pid 3> "),
                    (b"p\n", b"hello\npid 3> "),
                    (b"x\n", b"firefly> "),
                ):
                    if command:
                        os.write(master, command)
                    output = b""
                    while len(output) < len(expected):
                        assert select([process.stdout], [], [], 5)[0]
                        chunk = os.read(process.stdout.fileno(), 128)
                        assert chunk
                        output += chunk
                    assert output == expected
                os.write(master, b"exit\n")
                assert process.communicate(timeout=10) == (b"", b"")
                assert process.returncode == 0
            finally:
                if process.poll() is None:
                    process.kill()
    finally:
        os.close(master)
        os.close(slave)
    assert shell(disk, "cat note") == "hello"


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        for case in (binary, words, editor, interactive):
            case(Path(folder))
    print("Byte and word transfers, full media, seven editor transcripts, CRLF, cancellation and write failures passed.")
