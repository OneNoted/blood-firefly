from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from verify import BINARY, ROOT, firefly, signed


SAMPLES = "examples/wick/"
STREAM = SAMPLES + "stream.wick"
METER = SAMPLES + "meter.wick"
SLOTS = SAMPLES + "slots.wick"


def terminal(data):
    return "".join(
        chr(b) if b == 10 or 32 <= b < 127 else f"\\x{b:02x}" for b in data
    )


def expressions(a, b):
    x, y = signed(a), signed(b)
    cases = [
        ("a + b", a + b),
        ("a - b", a - b),
        ("a * b", a * b),
        ("a | b", a | b),
        ("a & b", a & b),
        ("a ^ b", a ^ b),
        ("~a", ~a),
        ("a << b", a << (b % 16)),
        ("a >> b", a >> (b % 16)),
        ("u16(i16(a) >> b)", x >> (b % 16)),
        ("u16(-i16(a))", -x),
        ("(a ^ b) + (a * 3 - (b & 15))", (a ^ b) + (a * 3 - (b & 15))),
        ("a / 8 + b % 16", a // 8 + b % 16),
        ("u16(a != 0 && (b == 0 || a < b))", a != 0 and (b == 0 or a < b)),
    ]
    if b:
        cases += [("a / b", a // b), ("a % b", a % b)]
    for left, right, u, v in [("a", "b", a, b), ("i16(a)", "i16(b)", x, y)]:
        for op, value in [
            ("==", u == v), ("!=", u != v), ("<", u < v),
            ("<=", u <= v), (">", u > v), (">=", u >= v),
        ]:
            cases.append((f"u16({left} {op} {right})", value))
    return cases


def expression_checks(path):
    count = 0
    for a, b in [
        (0, 0), (1, 1), (255, 7), (32767, 32768), (32768, 32767),
        (65535, 32768), (65535, 65535), (4097, 17), (57701, 3),
    ]:
        cases = expressions(a, b)
        for start in range(0, len(cases), 14):
            rows = [
                "fn main() -> u16 {", f"var a = {a}; var b = {b};", "put('[');",
            ]
            expected = bytearray(b"[")
            for expression, reference in cases[start:start+14]:
                literal = re.sub(r"\b[ab]\b", lambda m: str({"a": a, "b": b}[m[0]]), expression)
                for text in [expression, literal]:
                    rows.append(f"emit({text});")
                    expected.extend((reference & 65535).to_bytes(2, "little"))
                    count += 1
            rows += ["put(']'); return 0;", "}", "fn emit(n: u16) { put(n); put(n >> 8); }"]
            expected.extend(b"]")
            path.write_text("\n".join(rows))
            output = firefly("os", "30000", str(path))
            assert output.startswith(terminal(expected) + "\npid=1 exited"), (a, b, output)
    return count


def pipeline(folder):
    for text, quantum in [("", 1), ("one\ttwo\n \r\nthree\n", 3), ("café au lait", 19)]:
        data = text.encode()
        counts = f"{data.count(10)} {len(data.split())} {len(data)}"
        result = firefly("os", "30000", "--quantum", str(quantum), "--input", text, STREAM, METER)
        assert result.splitlines()[0] == counts, result
        assert result.count(f"result={len(data):04x}") == 2, result
    combined = folder / "pipeline.hex"
    combined.write_text(firefly("pack", STREAM, METER))
    loaded = firefly("load", str(combined), "15000", "one two")
    assert loaded.startswith("0 2 7\nhalt "), loaded
    listing = firefly("list", METER)
    assert " [24]" in listing
    stops = firefly("debug-os", "--input", "abc", STREAM, METER, "--", "break 2:decimal", "go", "clear", "go", "uart")
    assert "pid=2 line=24" in stops and stops.endswith("0 1 3"), stops


def installed(folder):
    disk = str(folder / "tools.img")
    asm = folder / "slot.ff"
    asm.write_text(firefly("compile", SLOTS))
    image = firefly("asm", SLOTS)
    assert firefly("asm", str(asm)) == image
    assert "install=yes" in firefly("check", SLOTS)
    assert "install=yes slots=3" in firefly("check", METER)
    firefly("disk", "new", disk)
    firefly("disk", "install", disk, "slots", SLOTS)
    asm.write_text(firefly("disk", "dis", disk, "slots"))
    assert firefly("asm", str(asm)) == image
    assert firefly("shell", "--ro", disk, "run slots", "run slots") == "slots 471.\nslots 471."


def diagnostics(path):
    path.write_text("fn main() -> u16 {\n  return missing;\n}")
    for command in [["check"], ["asm"], ["os", "10"], ["pack"]]:
        result = subprocess.run(
            [BINARY, "run", "--", *command, str(path)], cwd=ROOT, timeout=10,
            capture_output=True, text=True,
        )
        assert result.returncode == 2 and not result.stdout
        assert f"{path}:2:10: unknown local missing" in result.stderr, result.stderr
    firefly("run", SLOTS, expected=2)
    firefly("debug", METER, expected=2)


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as temp:
        folder = Path(temp)
        total = expression_checks(folder / "expressions.wick")
        pipeline(folder)
        installed(folder)
        diagnostics(folder / "bad.wick")
    print(f"Wick: {total} folded and register results, boot images, IPC, debug locations and installed tasks passed")
