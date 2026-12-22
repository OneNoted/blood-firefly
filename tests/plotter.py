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


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        spiral()
        bounce(Path(folder))
    print("Motor edge timing, limit switches, missed steps, 513 spiral points and bitmap export passed.")
