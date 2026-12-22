from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from hardware import parse_vcd
from verify import ROOT, firefly, signed


REGISTER = "mov add sub cmp and or xor shl shr sar mul adc sbc not rol ror".split()
IMMEDIATE = "- addw subi cmpi andi ori xori shli shri sari muli adci sbci - roli rori".split()
MASK = 65535


def reference(op, a, b, cin):
    prior = 5 if cin else 2
    overflow = False
    carry = False
    if op == "mov":
        return b, prior
    if op in ("add", "adc"):
        extra = cin if op == "adc" else 0
        value = a + b + extra
        carry = value > MASK
        overflow = not -32768 <= signed(a) + signed(b) + extra <= 32767
    elif op in ("sub", "cmp", "sbc"):
        borrow = 1 - cin if op == "sbc" else 0
        value = a - b - borrow
        carry = value >= 0
        overflow = not -32768 <= signed(a) - signed(b) - borrow <= 32767
    elif op == "mul":
        value = a * b
        carry = value > MASK
    elif op in ("and", "or", "xor", "not"):
        value = {"and": a & b, "or": a | b, "xor": a ^ b, "not": ~b}[op]
    else:
        count = b % 16
        if not count:
            return a, prior
        value = a
        for _ in range(count):
            if op in ("shl", "rol"):
                carry = value >= 32768
                value = (value * 2 + int(op == "rol" and carry)) % 65536
            else:
                carry = value % 2 == 1
                top = (op == "ror" and carry) or (op == "sar" and value >= 32768)
                value = value // 2 + int(top) * 32768
    value &= MASK
    flags = int(value == 0) + 2 * int(value >= 32768) + 4 * carry + 8 * overflow
    return (a if op == "cmp" else value), flags


def cases():
    left = (0, 1, 0x4001, 0x7FFF, 0x8000, 0x8001, 0xFFFF)
    right = (0, 1, 2, 15, 16, 17, 0x7FFF, 0x8000, 0xFFFF)
    for code, a, b, carry in product(range(16), left, right, (0, 1)):
        expected = reference(REGISTER[code], a, b, carry)
        yield a, b, carry, f"{REGISTER[code]} r0, r1", 0x1040 + code, expected
        if IMMEDIATE[code] != "-":
            yield a, b, carry, f"{IMMEDIATE[code]} r0, {b}", 0xE000 + code, expected


def check_batch(source, batch):
    rows = []
    for a, b, carry, instruction, _, _ in batch:
        rows.extend([f"li r0, {a}", f"li r1, {b}", f"cmpi r2, {1 - carry}", instruction, "sta r0, 4095"])
    source.write_text("\n".join(rows + ["halt"]))
    capture = firefly("debug", str(source), "vcd 4096")
    log = iter(parse_vcd(capture))
    assert next(log)["cycles"] == 0
    for case in batch:
        *_, opcode, expected = case
        for _ in range(3):
            next(log)
        alu = next(log)
        store = next(log)
        assert alu["instruction"] == opcode
        assert (store["bus_kind"], store["bus_address"]) == (2, 4095)
        actual = store["bus_value"], alu["flags"]
        assert actual == expected, (case, actual)
    assert next(log)["instruction"] == 0
    assert next(log, None) is None


if __name__ == "__main__":
    examples = list(cases())
    with TemporaryDirectory(dir=ROOT) as folder:
        source = Path(folder) / "alu.ff"
        for start in range(0, len(examples), 400):
            check_batch(source, examples[start:start + 400])
    print(f"{len(examples)} independent ALU result and flag comparisons passed.")
