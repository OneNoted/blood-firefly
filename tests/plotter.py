from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from hardware import parse_vcd
from verify import ROOT, firefly


def sheet(text):
    lines = text.splitlines()
    assert lines[:2] == ["P1", "32 32"] and len(lines) == 34
    pixels = set()
    for y, line in enumerate(lines[2:]):
        row = line.split()
        assert len(row) == 32 and set(row) <= {"0", "1"}
        pixels.update((x, y) for x, bit in enumerate(row) if bit == "1")
    return pixels


def trajectory(capture):
    pins = faults = moved = missed = 0
    position = [0, 0]
    rise = [-100, -100]
    fall = [-100, -100]
    change = [-100, -100]
    ink = set()
    for state in parse_vcd(capture):
        if state["bus_kind"] == 2 and state["bus_address"] == 0xFF90:
            now = state["cycles"] - 1
            new = state["bus_value"]
            if new & 16:
                ink.add(tuple(position))
            for axis, step in enumerate([1, 4]):
                direction = 2 * step
                if (new ^ pins) & direction:
                    change[axis] = now
                if (pins & step) and not (new & step):
                    fall[axis] = now
                if (new & step) and not (pins & step):
                    error = int(now - change[axis] < 2)
                    error += 4 * int(now - rise[axis] < 6 or now - fall[axis] < 2)
                    rise[axis] = now
                    target = position[axis] + (-1 if new & direction else 1)
                    if not error and target not in range(32):
                        error = 16
                    if error:
                        missed += 1
                        faults |= error << axis
                    else:
                        moved += 1
                        position[axis] = target
            pins = new
            if pins & 16:
                ink.add(tuple(position))
        x, y = position
        limits = (x == 0) + 2 * (x == 31) + 4 * (y == 0) + 8 * (y == 31)
        assert [state["plot_x"], state["plot_y"]] == position
        assert state["plot_pins"] == pins and state["plot_limits"] == limits
        assert (state["plot_faults"], state["plot_missed"]) == (faults, missed)
        assert (state["plot_moves"], state["plot_marks"]) == (moved, len(ink))
    return ink, faults


def spiral():
    name = "examples/spiral.ff"
    expected = {(0, 0)}
    x = y = 0
    for leg in range(32):
        dx, dy = [(1, 0), (0, 1), (-1, 0), (0, -1)][leg % 4]
        for _ in range(31 - 2 * (leg // 2)):
            x, y = x + dx, y + dy
            expected.add((x, y))
    assert len(expected) == 513 and (x, y) == (16, 16)
    ink, faults = trajectory(firefly("debug", name, "vcd 4000"))
    assert not faults and ink == expected
    assert sheet(firefly("debug", name, "go", "pbm")) == expected
    terminal = firefly("paper", name).splitlines()
    assert terminal[0].endswith("moves=512 missed=0 marks=513")
    assert terminal[1:33] == [
        "".join("#" if (col, row) in expected else "." for col in range(32))
        for row in range(32)
    ]
    firefly("debug", name, "pbm", "step", expected=2)


def bounce(folder):
    rng = Random(997)
    source = folder / "pulse.ff"
    code = []
    for _ in range(160):
        code += [f"li r0, {rng.randrange(32)}", "sta r0, 0xff90"] + ["nop"] * rng.randrange(4)
    source.write_text("\n".join([*code, "halt", ""]))
    ink, faults = trajectory(firefly("debug", source, "vcd 1024"))
    assert ink and faults & 3 and faults & 12 and faults & 48
    assert sheet(firefly("debug", source, "go", "pbm")) == ink


def render(path):
    commands = "".join(path.split())
    x = y = moves = 0
    marks = set()
    for i in range(0, len(commands), 3):
        target = [int(c, 32) for c in commands[i + 1:i + 3]]
        dx, dy = target[0] - x, target[1] - y
        moves += abs(dx) + abs(dy)
        if commands[i] == "L":
            length = max(abs(dx), abs(dy), 1)
            for k in range(length + 1):
                offsets = [
                    (1 if d >= 0 else -1) * ((2 * abs(d) * k + length) // (2 * length))
                    for d in (dx, dy)
                ]
                marks.add((x + offsets[0], y + offsets[1]))
        x, y = target
    return marks, moves, (x, y)


def vectors(folder):
    disk = folder / "studio.img"
    path = folder / "path"
    program = "examples/wick/plot.wick"
    firefly("disk", "new", disk)
    path.write_text("M00" * 43)
    firefly("disk", "import", disk, "path", path)
    assert "result=fffc" in firefly("os", "8000", "--ro", disk, program)
    firefly("shell", "--disk", disk, "rm path")
    firefly("disk", "install", disk, "plot", program)
    assert firefly("shell", "--ro", disk, "run plot") == "exit 65534"
    flags = ["debug-shell", "--ro", disk, "feed run plot"]
    rng = Random(31)
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUV"
    cases = [
        (ROOT / "examples/sail.path").read_text(),
        "L00 M11L11 M22 L33\r\nMVV LVV",
        "MGG LVO LGG LOV LGG L8V LGG L0O LGG L08 LGG L80 LGG LO0 LGG LV8",
        "M22L62L34L76L7AL42L22",
        "M0VL00LV0LVVL0V".ljust(128),
    ]
    for _ in range(3):
        cases.append(" ".join(
            rng.choice("MLL") + rng.choice(alphabet) + rng.choice(alphabet)
            for _ in range(10)
        ))
    for i, data in enumerate(cases):
        path.write_text(data)
        firefly("disk", "import", disk, "path", path, "--replace")
        snapshot = disk.read_bytes()
        expected, moves, (x, y) = render(data)
        output = firefly("shell", "--ro", disk, "run plot")
        assert output.startswith(f"plot x={x} y={y} pins=0000 ")
        assert f"faults=0000 moves={moves} missed=0 marks={len(expected)}" in output
        assert sheet(firefly(*flags, "go 100000", "pbm")) == expected
        if i == 0:
            assert len(expected) == 219 and moves == 424
            assert "slots=7/7" in firefly("disk", "check", disk)
            capture = firefly(*flags, "watch write 0xff93", "go 60000", "vcd 512")
            samples = list(parse_vcd(capture))
            assert samples[0]["bus_kind"] == 0
            assert max(row["plot_moves"] for row in samples) == 38
            assert trajectory(capture) == (set(), 0)
        assert snapshot == disk.read_bytes()
    for tail, code in [("X55", 1), ("L", 2), ("M0", 2), ("L0W", 3), ("LaV", 3), ("M 4", 3)]:
        path.write_text("L44 L80 " + tail)
        firefly("disk", "import", disk, "path", path, "--replace")
        assert firefly("shell", "--ro", disk, "run plot") == f"exit {code}"
        assert not sheet(firefly(*flags, "go 40000", "pbm"))
    path.write_text("M55MV0")
    firefly("disk", "import", disk, "path", path, "--replace")
    state = firefly(*flags, "go 40000", "plotter")
    assert "x=31 y=0" in state and "marks=0" in state


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        spiral()
        bounce(Path(folder))
        vectors(Path(folder))
    print("Stepper timing, faults, 513 spiral points and eight installed vector drawings passed.")
