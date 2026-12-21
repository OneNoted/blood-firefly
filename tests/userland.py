from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from verify import BINARY, ROOT, firefly


def run_input(data):
    proc = subprocess.run(
        [BINARY, "run", "--", "shell"],
        cwd=ROOT, input=data, capture_output=True, timeout=15, check=True,
    )
    return proc.stdout.decode("ascii")


def console():
    cases = [[0], [1, 2, 3], [32767, 32768], [65535, 1], [65536], [135, 900, 12]]
    commands = ["sum " + " ".join(map(str, operands)) for operands in cases]
    answers = [str(sum(terms)) if sum(terms) <= 65535 else "?" for terms in cases]
    script = "\n".join(commands)
    assert firefly("shell", *commands).splitlines() == answers
    assert run_input(script.encode()).splitlines() == answers
    assert run_input(b"echo wide\x08\x08se\r\n\xff\necho fine\nexit\n") == (
        "wise\nline rejected\nfine\n"
    )
    with TemporaryDirectory(dir=ROOT) as folder:
        paths = []
        for app in ("shell", "tools"):
            path = Path(folder) / f"{app}.ff"
            path.write_text(firefly("app", app))
            paths.append(str(path))
        task_output = firefly(
            "os", "30000", "--quantum", "11", "--input", script, *paths
        )
        assert task_output.splitlines()[:len(answers)] == answers


def debugger():
    trace = firefly(
        "debug", "examples/sort.ff", "break shift", "go", "mark", "clear", "go",
        "mem data 8", "restore", "go", "mem data 8",
    ).splitlines()
    assert trace[1].startswith("break ") and "line=" in trace[1]
    expected = sorted([10, -111, 6, 32767, -4, 0, 1, -32768])
    assert trace[-1] == trace[-4]
    assert trace[-1].split()[1:] == [f"{n & 65535:04x}" for n in expected]
    trace = firefly(
        "debug-os", "examples/os/bounds.ff", "--", "catch fault", "go",
        "regs 1", "clear", "go", "tasks",
    ).splitlines()
    assert trace[1].startswith("fault 5 pid=1 pc=0002 ")
    assert "r0=beef" in trace[2]
    assert trace[-1].startswith("pid=1 fault")
    output = firefly(
        "debug-shell", "line sum 11 31", "break 1:sum", "go", "clear", "go", "uart"
    )
    assert "pid=1 line=" in output
    assert output.endswith("\n42")


if __name__ == "__main__":
    console()
    debugger()
    print("Piped and scripted shells, extracted guest programs and debugger replay passed.")
