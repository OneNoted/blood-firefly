from pathlib import Path
from struct import unpack
from tempfile import TemporaryDirectory

from verify import ROOT, firefly


def program(folder, disk, name, example):
    source = f"examples/os/{example}.ff"
    original = firefly("asm", source)
    size = len(original.split())
    assert 1 <= size <= 62
    assert firefly("disk", "install", disk, name, source) == f"installed {name} words={size}"
    extracted = folder / f"{name}.ff"
    extracted.write_text(firefly("disk", "dis", disk, name))
    assert firefly("asm", str(extracted)) == original
    return [int(word, 16) for word in original.split()]


def check_panel(text, rows, frames=1):
    timing, _, pixels = text.partition("\n")
    assert timing.startswith(f"frame={frames} span="), text
    assert timing.endswith("unsafe=0 dwell=4,4,4,4,4,4,4,4"), text
    expected = "\n".join("".join("@" if bit else " " for bit in row) for row in rows)
    assert pixels == expected.rstrip(), (pixels, expected)


def bars(folder):
    disk = str(folder / "bars.img")
    firefly("disk", "new", disk)
    words = program(folder, disk, "bars", "bars")
    image = unpack("<1024H", Path(disk).read_bytes())
    assert list(image[128:130 + len(words)]) == [0xF1A0, len(words), *words]
    for levels in ["01234568", "88001850", "00000000", "88888888"]:
        panel = firefly("shell", "--disk", disk, "put levels " + levels, "run bars")
        rows = [[int(n) >= y for n in levels] for y in range(8, 0, -1)]
        check_panel(panel, rows)
    for bad in ["12", "00000009", "abcde123", "123456780"]:
        assert firefly("shell", "--disk", disk, "put levels " + bad, "run bars") == "exit 1"
    before = Path(disk).read_bytes()
    firefly("disk", "install", disk, "levels", "examples/os/signal.ff", expected=2)
    assert Path(disk).read_bytes() == before


def next_row(cells):
    return [
        (110 >> (4 * cells[x - 1] + 2 * cells[x] + cells[(x + 1) % 8])) & 1
        for x in range(8)
    ]


def colony(folder):
    disk = str(folder / "history.img")
    firefly("disk", "new", disk)
    program(folder, disk, "colony", "colony")
    rows = [[0] * 8 for _ in range(8)]
    rows[-1][4] = 1
    generation = 0
    for steps in [1, 4, 3, 5]:
        panel = firefly("shell", "--disk", disk, *(["run colony"] * steps))
        for _ in range(steps):
            rows = rows[1:] + [next_row(rows[-1])]
        check_panel(panel, rows, steps)
        generation += steps
        words = unpack("<1024H", Path(disk).read_bytes())
        sector = 4 + (generation - 1) % 2
        expected = [sum(bit << (7 - x) for x, bit in enumerate(row)) for row in rows]
        assert list(words[sector * 64:sector * 64 + 8]) == expected
    assert firefly("shell", "--ro", disk, "run colony") == "exit 65530"
    assert firefly("shell", "--disk", disk, "put cells bad", "run colony", "cat cells") == (
        "exit 1\nbad"
    )


def lifecycle(folder):
    disk = str(folder / "launch.img")
    firefly("disk", "new", disk)
    program(folder, disk, "duet", "duet")
    program(folder, disk, "bounds", "bounds")
    output = firefly("shell", "--ro", disk, "run duet", "run bounds", "run duet", "ps")
    assert output.splitlines()[:4] == ["=*", "fault 5", "=*", "pid state turns ins"]
    assert len(output.splitlines()) == 6
    trace = firefly(
        "debug-os", "examples/os/duet.ff", "--", "catch call", "go", "go", "clear",
        "break 2:4", "go", "tasks", "regs 2", "clear", "go", "uart",
    )
    assert "pid=2 dynamic mov r0, r2" in trace
    assert "pid=1 joining " in trace and "r2=0015" in trace
    assert trace.endswith("\n=*")


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        for case in (bars, colony, lifecycle):
            case(Path(folder))
    print("Application images, nested joins, bar heights and 13 persistent Rule 110 generations passed.")
