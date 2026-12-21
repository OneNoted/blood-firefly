from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
BINARY = subprocess.check_output(
    ["mise", "which", "transfusion"], cwd=ROOT, text=True
).strip()


def firefly(*args, expected=0):
    result = subprocess.run(
        [BINARY, "run", "--", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=15,
    )
    if result.returncode != expected:
        raise AssertionError((args, result.stdout, result.stderr))
    return result.stdout.strip()


def execute(words):
    output = firefly("hex", "250", *(f"{w:04x}" for w in words))
    state, *fields = output.split()
    assert state == "halt"
    return {k: int(v, 16) for k, v in (f.split("=") for f in fields) if k.startswith("r")}


def division():
    image = [int(w, 16) for w in firefly("asm", "examples/divmod.ff").split()]
    assert image[:4:2] == [0x2000, 0x2200]
    for dividend in (0, 1, 123, 32767, 32768, 56789, 65535):
        for divisor in (0, 1, 3, 123, 32768, 65535):
            image[1], image[3] = dividend, divisor
            regs = execute(image)
            reference = divmod(dividend, divisor) if divisor else (65535, dividend)
            assert (regs["r2"], regs["r3"]) == reference, (dividend, divisor, regs)


def signed(word):
    return int.from_bytes(word.to_bytes(2, "big"), "big", signed=True)


def branches():
    program = [0x2000, 0, 0x2200, 0]
    for condition in range(15):
        program.extend([0x1043, 0x8002 | condition << 8, 0xE405, 1 << condition])
    program.append(0)
    cases = (0, 1, 0x7FFE, 0x7FFF, 0x8000, 0x8001, 0xFFFF)
    for a in cases:
        for b in cases:
            program[1], program[3] = a, b
            x, y = signed(a), signed(b)
            negative = signed((a - b) % 65536) < 0
            overflow = not -32768 <= x - y <= 32767
            truth = [
                True, a == b, a != b, a >= b, a < b, negative, not negative,
                overflow, not overflow, x < y, x >= y, x <= y, x > y, a <= b, a > b,
            ]
            skipped = sum(1 << i for i, taken in enumerate(truth) if not taken)
            assert execute(program)["r2"] == skipped, (a, b)


def roundtrips():
    with TemporaryDirectory(dir=ROOT) as folder:
        source = Path(folder) / "rebuilt.ff"
        for path in sorted((ROOT / "examples").rglob("*.ff")):
            encoded = firefly("asm", str(path))
            source.write_text(firefly("dis", *encoded.split()) + "\n")
            assert firefly("asm", str(source)) == encoded, path


def source_boundaries():
    with TemporaryDirectory(dir=ROOT) as folder:
        source = Path(folder) / "input.ff"
        alias = Path(folder) / "link.ff"
        alias.symlink_to(source)
        source.write_bytes(b"\xef\xbb\xbfhalt\n")
        assert firefly("asm", str(alias)) == "0000"
        source.write_bytes(b"halt\n" + b"\n" * 65531)
        assert firefly("asm", str(source)) == "0000"
        source.write_bytes(b"halt\n" + b"\n" * 65532)
        firefly("asm", str(alias), expected=2)
        source.write_bytes(b"nop\n\xff")
        disk = str(Path(folder) / "bad.img")
        firefly("disk", "new", disk)
        before = Path(disk).read_bytes()
        for args in [("asm",), ("load",), ("os", "100"), ("disk", "install", disk, "bad")]:
            result = subprocess.run(
                [BINARY, "run", "--", *args, str(source)], cwd=ROOT,
                capture_output=True, timeout=5,
            )
            assert result.returncode == 2 and result.stdout == b""
            assert result.stderr.endswith(b"input.ff: invalid UTF-8 at byte 4\n"), result.stderr
        assert Path(disk).read_bytes() == before
        source.write_bytes(b"\x1b[31mhalt")
        result = subprocess.run(
            [BINARY, "run", "--", "asm", str(source)], cwd=ROOT, capture_output=True, timeout=5,
        )
        assert result.returncode == 2 and b"\\x1b" in result.stderr and b"\x1b" not in result.stderr
        firefly("asm", folder, expected=2)


if __name__ == "__main__":
    division()
    branches()
    roundtrips()
    source_boundaries()
    assert firefly("hex", "1", "ffff", expected=1).startswith("illegal ffff")
    assert firefly("hex", "0", "0", expected=2) == ""
    assert firefly("hex", "4", "80ff", expected=3).startswith("budget cycles=4")
    print("Division, all comparison branches, example round trips, input bounds and exit codes passed.")
