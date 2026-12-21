from collections import deque
from pathlib import Path
from tempfile import TemporaryDirectory

from verify import ROOT, firefly


def portable(folder):
    paths = ["examples/os/source.ff", "examples/os/hex.ff"]
    kernel_path = folder / "supervisor.ff"
    kernel_path.write_text(firefly("kernel"))
    supervisor = firefly("asm", str(kernel_path)).split()
    image = firefly("pack", "--quantum", "7", *paths)
    words = image.split()
    assert len(words) == 4096
    reference = ["0000"] * 4096
    reference[:len(supervisor)] = supervisor
    reference[0x5F0:0x5F2] = ["0002", "0007"]
    for pid, path in enumerate(paths):
        app = firefly("asm", path).split()
        start = 2048 + 512 * pid
        reference[start:start + len(app)] = app
    assert words == reference
    disk = folder / "boot.hex"
    disk.write_text(image)
    text = "Four slots, many bytes!"
    loaded = firefly("load", str(disk), "30000", text).splitlines()
    native = firefly(
        "os", "30000", "--quantum", "7", "--input", text, *paths
    ).splitlines()
    assert loaded[0] == native[0] == text.encode().hex().upper()
    assert loaded[-1] == native[-1]
    raw = firefly("hex", "2000", *words).splitlines()
    assert raw[-1].startswith("halt cycles=")


def scheduling(folder):
    paths = []
    jobs = []
    for pid, bursts in enumerate([[7, 0, 3], [3, 5], [0, 8, 2], [6]], 1):
        path = folder / f"task{pid}.ff"
        paths.append(str(path))
        assembly = []
        steps = []
        for i, count in enumerate(bursts):
            byte = chr(64 + pid + 4 * i)
            assembly.extend([f"li r0, {ord(byte)}", *(["nop"] * count), "svc 1"])
            steps.extend([None] * (1 + count) + [byte])
        path.write_text("\n".join(assembly + ["svc 0"]))
        jobs.append(steps + ["exit"])
    for quantum in (1, 2, 7, 32):
        ready = deque(range(len(jobs)))
        work = [deque(job) for job in jobs]
        expected = ""
        turns = [0] * len(jobs)
        while ready:
            job = ready.popleft()
            turns[job] += 1
            for _ in range(quantum):
                event = work[job].popleft()
                if event == "exit":
                    break
                if event:
                    expected += event
                    break
            if work[job]:
                ready.append(job)
        output = firefly("os", "10000", "--quantum", str(quantum), *paths).splitlines()
        assert len(output) == len(jobs) + 2
        assert output[0] == expected, (quantum, output[0], expected)
        for i, row in enumerate(output[1:-1]):
            assert row.startswith(f"pid={i+1} exited ")
            info = dict(field.split("=") for field in row.split() if "=" in field)
            assert int(info["instructions"]) == len(jobs[i])
            assert int(info["dispatches"]) == turns[i]
            assert int(info["preemptions"]) == turns[i] - sum(bool(x) for x in jobs[i])


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        portable(Path(folder))
        scheduling(Path(folder))
    assert "fault" in firefly("os", "500", "examples/os/bounds.ff", expected=1)
    assert "receiving" in firefly("os", "500", "examples/os/hex.ff", expected=4)
    print("Portable boot, independent scheduling, IPC and task fault checks passed.")
