from subprocess import run

from verify import BINARY, ROOT
from wick import STREAM, METER


def debugger(args, data, status=0):
    result = run(
        [BINARY, "run", "--", *args, "-i"],
        cwd=ROOT, timeout=12, capture_output=True, input=data,
    )
    assert result.returncode == status, (result.stdout, result.stderr)
    assert b"debug> " not in result.stdout
    return result.stdout.decode(), result.stderr.decode()


def nested():
    text = "one two three"
    lines = (ROOT / METER).read_text().splitlines()
    stop = next(i for i, line in enumerate(lines, 1) if line.strip() == "put(c);")
    commands = [
        f"break 2:@{stop}", "go 50000", "clear", "source 2", "stack 2",
        "locals 2", "locals 2 1", "locals 2 2", "mark", "finish 2",
        "next 2", "restore", "finish 2", "next 2", "go 20000", "uart",
    ]
    output, errors = debugger(
        ["debug-os", "--quantum", "2", "--input", text, STREAM, METER, "--"],
        "\r\n".join(commands).encode(),
    )
    assert not errors
    assert f"pid=2 line={stop} " in output
    assert f"> {stop} {lines[stop-1]}" in output
    assert "#0 digit" in output and "#1 decimal" in output and "#2 main" in output
    for name, value in {
        "remainder": len(text) % 10, "place": 10, "c": ord(str(len(text))[0]),
        "lines": 0, "bytes": len(text), "words": len(text.split()),
    }.items():
        assert f"{name}:u16={value} (" in output, output
    assert "inside:bool=true" in output
    for tag in ("finish cycle=", "next cycle="):
        stops = [line for line in output.splitlines() if line.startswith(tag)]
        assert len(stops) == 2 and stops[0] == stops[1], output
    assert output.rstrip().endswith("0 3 13"), output


def console():
    output, errors = debugger(
        ["debug-shell", "attach"],
        b"go\nmark\nline sum 2 3\ngo\nuart\nrestore\nline echo second\ngo\nuart\neof\ngo\nquit\nignored\n",
    )
    assert not errors
    assert "\n5\n" in output and "\nsecond\n" in output, output
    assert output.count("input cycle=") == 3 and "halt cycle=" in output, output


def limits():
    bare = ["debug", "examples/greeting.ff"]
    output, errors = debugger(bare, b"\xff\nstep\n" + b"x" * 1025 + b"\nwhere\nvcd 12\ngo\nuart", 2)
    assert "invalid UTF-8" in errors and "1024 bytes" in errors and "scripted" in errors
    assert output.count("cycle=1 ") == 2 and "$timescale" not in output
    assert output.rstrip().endswith("status: ready, 8x8")
    output, errors = debugger(bare, b"where\n" * 257, 2)
    assert len(output.splitlines()) == 256 and "256 commands" in errors
    output, errors = debugger(bare, b" " * 65537, 2)
    assert not output and "64 KiB" in errors


if __name__ == "__main__":
    nested()
    console()
    limits()
    print("Source debugger: nested frames, replayed steps, split commands, recovery and budgets passed.")
