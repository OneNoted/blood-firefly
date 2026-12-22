from pathlib import Path
from random import Random
from struct import unpack
from tempfile import TemporaryDirectory

from applications import check_panel
from storage import header, volume
from verify import ROOT, firefly


LIFE = "examples/wick/life.wick"
RIPPLE = "examples/wick/ripple.wick"


def bits(rows):
    return [[bool(value & (128 >> x)) for x in range(8)] for value in rows]


def evolve(rows):
    cells = bits(rows)
    next_rows = [0] * 8
    for y in range(8):
        for x in range(8):
            count = sum(
                cells[(y + dy) % 8][(x + dx) % 8]
                for dy in (-1, 0, 1)
                for dx in (-1, 0, 1)
                if dx or dy
            )
            if count == 3 or count == 2 and cells[y][x]:
                next_rows[y] |= 128 >> x
    return next_rows


def guest_frame(disk, program, expected):
    result = firefly("os", "22000", "--disk", str(disk), program)
    frame, _, tasks = result.partition("\npid=1 ")
    assert "result=0000" in tasks, result
    check_panel(frame.rstrip(), bits(expected))


def check_life(disk):
    firefly("disk", "new", str(disk))
    seed = [64, 32, 224, 0, 0, 0, 0, 0]
    rows = seed
    for generation in range(6):
        guest_frame(disk, LIFE, rows)
        words = unpack("<1024H", disk.read_bytes())
        pos = (2 + generation % 2) * 64
        assert list(words[pos:pos + 8]) == rows
        rows = evolve(rows)
    random = Random(765)
    fixtures = [
        [128, 1, 0, 0, 0, 0, 128, 3],
        [255] * 8, [0] * 8,
        *[[random.randrange(256) for _ in range(8)] for _ in range(6)],
    ]
    for rows in fixtures:
        original = header(8, {0: ("life", 0, rows)})
        disk.write_bytes(volume(original, header(7, {}), {2: rows}))
        result = evolve(rows)
        guest_frame(disk, LIFE, result)
        updated = header(9, {0: ("life", 1, result)})
        assert disk.read_bytes() == volume(original, updated, {2: rows, 3: result})
    for bad, status in [([1], "0001"), ([0] * 7 + [256], "0002")]:
        original = volume(header(8, {0: ("life", 0, bad)}), header(7, {}), {2: bad})
        disk.write_bytes(original)
        output = firefly("os", "22000", "--disk", str(disk), LIFE)
        assert f"result={status}" in output and "frame=" not in output
        assert disk.read_bytes() == original


def check_ripple(disk):
    firefly("disk", "new", str(disk))
    rows = [0] * 8
    for _ in range(10):
        rows = rows[1:] + [(5 * rows[-1] + 1) % 256]
        guest_frame(disk, RIPPLE, rows)
    snapshot = disk.read_bytes()
    output = firefly("os", "12000", "--ro", str(disk), RIPPLE)
    assert "result=fffa" in output and "frame=" not in output
    assert disk.read_bytes() == snapshot


def installed_ripple(disk):
    firefly("disk", "new", str(disk))
    image = firefly("asm", RIPPLE).split()
    assert len(image) <= 62
    firefly("disk", "install", str(disk), "ripple", RIPPLE)
    rows = [0] * 8
    for steps in [3, 5, 2]:
        output = firefly("shell", "--disk", str(disk), *(["run ripple"] * steps))
        for _ in range(steps):
            rows = rows[1:] + [(5 * rows[-1] + 1) % 256]
        check_panel(output, bits(rows), steps)
    snapshot = disk.read_bytes()
    assert firefly("shell", "--ro", str(disk), "run ripple") == "exit 65530"
    assert disk.read_bytes() == snapshot


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        check_life(Path(folder) / "life.img")
        check_ripple(Path(folder) / "ripple.img")
        installed_ripple(Path(folder) / "installed.img")
    print("Wick display tasks: 25 direct frames, ten installed launches, toroidal neighborhoods and disk contents passed.")
