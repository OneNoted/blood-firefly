from pathlib import Path
import re
from tempfile import TemporaryDirectory

from bands import coefficients
from hardware import parse_vcd
from source_debug import debugger
from verify import ROOT, firefly, signed
from wick import METER, STREAM


def arithmetic(folder):
    program = folder / "sum.ff"
    program.write_text("""li r0, 0
li r1, 199
loop: add r0, r1
sta r0, 300
addi r1, -1
bne loop
halt
""")
    states = [(0, 0, 0, 0), (2, 0, 0, 0)]
    total = 0
    for n in range(199, 0, -1):
        states.extend([
            (4, total, n, total), (5, total + n, n, total),
            (7, total + n, n, total + n), (8, total + n, n - 1, total + n),
        ])
        total += n
    states.append((9, total, 0, total))
    probes = [798, 789, 702, 550, 519, 512, 511, 510, 334, 77, 9, 6, 4, 3, 2, 1, 0]
    commands = [s for cycle in probes for s in (f"rewind {cycle}", "regs", "mem 300 1")]
    lines = firefly("debug", program, "record", "go", *commands).splitlines()
    assert lines[1].startswith("halt cycle=799 ")
    for i, cycle in enumerate(probes):
        at, regs, mem = lines[2 + 3*i:5 + 3*i]
        pc, a, b, saved = states[cycle]
        assert at.startswith(f"rewind cycle={cycle} pc={pc:04x} ")
        assert f"r0={a:04x} r1={b:04x} " in regs
        assert mem == f"012c  {saved:04x}"
    output = firefly("debug", program, "record", "go", "last write 300", "last write 300")
    assert "cycle=795 pc=0005" in output and "cycle=791 pc=0005" in output


def wave():
    args = ["debug-os", "--input", "abc", "--quantum", "7", STREAM, METER, "--"]
    trace = list(parse_vcd(firefly(*args, "vcd 540")))
    assert len(trace) == 541
    for run in ("go 540", "profile 540"):
        output = firefly(*args, "record", run, "past 64", "last call 7")
        lines = output.splitlines()
        access = lines[-65:-1]
        for n, line in enumerate(access, 476):
            sample = trace[n + 1]
            assert line.startswith(f"cycle={n} pc={sample['event_pc']:04x} ")
            if sample["origin"] == 1:
                pid = (sample["context"] - 0x600) // 32 + 1
                assert f" pid={pid} " in line
            if sample["bus_kind"]:
                mode = "read" if sample["bus_kind"] == 1 else "write"
                assert f"{mode} {sample['bus_address']:04x} = {sample['bus_value']:04x}" in line
        last = max(i - 1 for i, row in enumerate(trace) if row["event"] == 4 and row["detail"] == 7)
        assert lines[-1].startswith(f"last call 7 cycle={last} ")


def recording(folder):
    disk = folder / "waves.img"
    name = "examples/wick/bands.wick"
    firefly("disk", "new", disk)
    firefly("disk", "install", disk, "bands", name)
    initial = disk.read_bytes()
    args = ["debug-shell", "--disk", disk, "--signal", "128:0,1023", "--symbols", "bands", name]
    out = firefly(
        *args, "feed run bands 32", "record", "go 30000", "history", "modules",
        "last file bands @33", "buffer 3:record", "previous 3", "locals 3",
        "last write 0xff31", "drive", "step", "drive", "go 10", "drive",
        "back 8", "drive", "go 2000", "modules",
    )
    assert out.count("bands waiting") == 2
    assert "pid=3 file=bands line=33" in out and "line=32" in out
    assert "count:u16=16" in out and "period:u16=32" in out
    raw = [int(value) for value in re.findall(r"^record\[\d+\] [0-9a-f]{4} (\d+)", out, re.M)]
    assert len(raw) == 16 and coefficients(raw[:8]) == list(map(signed, raw[8:]))
    assert re.findall(r"remaining=(\d+) reads=\d+ writes=(\d+)", out) == [
        ("0", "1"), ("3", "1"), ("0", "2"), ("1", "1"),
    ]
    halts = re.findall(r"^halt cycle=(\d+)", out, re.M)
    assert len(halts) == 2 and halts[0] == halts[1]
    assert disk.read_bytes() == initial


def interactive():
    data = b"record\ngo\nlast write 0xff01\nstep\npast 1\nrewind 9999\nhistory\ngo\nuart\n"
    text, err = debugger(["debug", "examples/greeting.ff"], data, status=2)
    assert "expected an earlier cycle" in err, err
    assert "last write ff01" in text and "recording first=" in text
    assert text.rstrip().endswith("status: ready, 8x8")


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        arithmetic(Path(folder))
        wave()
        recording(Path(folder))
    interactive()
    print("Reverse execution matched 17 CPU states, 128 VCD events, a collected process and an in-flight disk write.")
