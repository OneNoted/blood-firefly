from pathlib import Path
from random import Random
import re
from struct import pack, unpack
from tempfile import TemporaryDirectory

from analog import level
from applications import check_panel
from storage import shell
from verify import ROOT, firefly


def crossings(row):
    return sum(a != b for a, b in zip(row, row[1:]))


def signs():
    basis = [
        [(-1) ** bin(x & mask).count("1") for x in range(8)]
        for mask in range(8)
    ]
    ordered = sorted(basis, key=crossings)
    assert list(map(crossings, ordered)) == list(range(8))
    return ordered


def coefficients(samples):
    return [
        sum((x - 512) * sign for x, sign in zip(samples, row))
        for row in signs()
    ]


def record(disk, samples, output):
    values = coefficients(samples)
    heights = [(abs(n) + 511) // 512 for n in values]
    check_panel(output, [[h >= y for h in heights] for y in range(8, 0, -1)])
    assert sum(n * n for n in values) == 8 * sum((x - 512) ** 2 for x in samples)
    path = disk.with_suffix(".bin")
    firefly("disk", "export", disk, "wave", path, "--words")
    actual = unpack("<8H8h", path.read_bytes())
    path.unlink()
    assert list(actual) == samples + values, (actual, samples, values)


def capture(disk):
    for interval, span, points in [
        (4, 17, [512]),
        (12, 31, [0, 1000, 1, 770, 820]),
        (32, 128, [0, 1023]),
        (512, 2048, [997, 13]),
    ]:
        command = f"run bands {interval}"
        flags = ["--disk", disk, "--signal", f"{span}:" + ",".join(map(str, points))]
        trace = firefly(
            "debug-shell", *flags, f"feed {command}", "watch write 0xff86", "go 40000"
        )
        trigger = int(re.search(r"write ff86 = 0008 .*cycle=(\d+)", trace)[1]) - 1
        samples = [level(trigger + i * interval, span, points) for i in range(8)]
        output = firefly("shell", *flags, command)
        record(disk, samples, output)
        assert shell(disk, "run bands 1").partition("\n")[2] == output.partition("\n")[2]
    snapshot = disk.read_bytes()
    assert firefly("shell", "--ro", disk, "run bands") == "exit 65530"
    assert shell(disk, "run bands 3") == "exit 1"
    assert disk.read_bytes() == snapshot


def replay(disk):
    raw = disk.with_suffix(".raw")
    rng = Random(1977)
    cases = [[512 + 256 * sign for sign in row] for row in signs()]
    cases += [[rng.randrange(1024) for _ in range(8)] for _ in range(3)]
    cases += [[0] * 8, [1023] * 8, [0, 1023] * 4]
    for samples in cases:
        raw.write_bytes(pack("<8H", *samples))
        firefly("disk", "import", disk, "wave", raw, "--words", "--replace")
        record(disk, samples, shell(disk, "run bands 1"))
    for data, status in [([1], 2), ([0] * 9, 2), ([1] * 7 + [1024], 3), ([65535] * 8, 3)]:
        raw.write_bytes(pack(f"<{len(data)}H", *data))
        firefly("disk", "import", disk, "wave", raw, "--words", "--replace")
        snapshot = disk.read_bytes()
        assert shell(disk, "run bands 1") == f"exit {status}"
        assert disk.read_bytes() == snapshot


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        disk = Path(folder) / "lab.img"
        firefly("disk", "new", disk)
        for app in ("scope", "bands"):
            firefly("disk", "install", disk, app, f"examples/wick/{app}.wick")
        assert "slots=6/7" in firefly("disk", "check", disk)
        assert shell(disk, "run bands 1") == "exit 2"
        capture(disk)
        assert "slots=7/7" in firefly("disk", "check", disk)
        replay(disk)
    print("Four ADC traces and 14 replay records matched signed Walsh products, energy and LED rows.")
