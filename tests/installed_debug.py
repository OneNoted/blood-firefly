from pathlib import Path
import re
from struct import unpack
from tempfile import TemporaryDirectory

from hardware import parse_vcd
from source_debug import debugger
from verify import ROOT, firefly


def inspect_words(text, name):
    matches = re.findall(rf"^{name}\[(\d+)\] ([a-f0-9]{{4}}) (\d+) ", text, re.M)
    for index, (slot, word, number) in enumerate(matches):
        assert int(slot) == index
        assert int(word, 16) == int(number)
    return [int(number) for _, _, number in matches]


def bench(folder):
    disk = folder / "test.img"
    path = "examples/wick/settle.wick"
    source = (ROOT / path).read_text().splitlines()
    stop = next(i for i, line in enumerate(source, 1) if "total = total +" in line)
    save = next(i for i, line in enumerate(source, 1) if "let saved =" in line)
    firefly("disk", "new", disk)
    firefly("disk", "install", disk, "settle", path)
    before = disk.read_bytes()
    options = ["debug-shell", "--disk", disk, "--symbols", "settle", path, "feed run settle 732"]
    vcd = firefly(*options, "watch write 0xff86", "go 40000", "clear", "vcd 150")
    rows = list(parse_vcd(vcd))
    reads = [
        row["bus_value"] for row in rows
        if row["bus_kind"] == 1 and row["bus_address"] == 0xFF88
    ]
    assert len(reads) == 8
    commands = [
        "modules", f"break-file settle @{stop}", "go 40000", "modules", "clear",
        "source 3", "stack 3", "locals 3", "locals 3 1", "buffers 3", "buffer 3:readings",
        "mark", "watch write 3:curve[4]", "go", "clear", "restore", "finish 3",
        f"break-file settle @{save}", "go 40000", "buffer 3:curve 17", "clear",
        "finish 3", "go", "uart", "modules",
    ]
    text, err = debugger(options, ("\n".join(commands) + "\n").encode())
    assert err == "", err
    assert preserve_lines(source, text, stop, 3, "settle")
    assert "#0 average" in text and "#1 main" in text and "target:u16=732" in text
    assert "duty:u16=32" in text and "total:u16=4" in text
    assert "settle pid=3 loaded=" in text and text.count("settle waiting words=") == 2
    assert inspect_words(text, "readings") == reads
    mean = (sum(reads) + 4) // 8
    assert re.search(rf"^write [a-f0-9]{{4}} = {mean:04x} from=", text, re.M)
    curve = inspect_words(text, "curve")
    assert len(curve) == 17 and curve[3:5] == [32, mean]
    assert "exited pid=3 result=0000" in text
    assert disk.read_bytes() == before
    result = firefly("shell", "--disk", disk, "run settle 732")
    assert result in text
    media = unpack("<1024H", disk.read_bytes())
    slot = next(i for i in range(2, 58, 8) if media[i:i + 6] == tuple(b"curve\0"))
    length = media[slot + 6] & 0x7FFF
    sector = 2 + 2 * ((slot - 2) // 8) + (media[slot + 6] >> 15)
    assert list(media[sector * 64:sector * 64 + length]) == curve[:length]


def preserve_lines(source, text, line, pid, name):
    return f"pid={pid} file={name} line={line} " in text and f"> {line} {source[line-1]}" in text


def family(folder):
    child = folder / "inc.wick"
    parent = folder / "owner.wick"
    disk = folder / "family.img"
    child.write_text("""fn main(input: u16) -> u16 {
    let product = input * 7;
    yield();
    return product + 1;
}
""")
    parent.write_text("""fn main() -> u16 {
    let child = launch("inc", 42);
    return join(child);
}
""")
    firefly("disk", "new", disk)
    for name, program in [("inc", child), ("owner", parent), ("alias", child)]:
        firefly("disk", "install", disk, name, program)
    bindings = ["--ro", disk, "--symbols", "inc", child]
    shell = ["debug-shell", *bindings, "--symbols", "owner", parent, "--symbols", "alias", child]
    commands = ["break-file inc @4", "go 40000", "modules", "source 4", "locals 4", "locals 3",
                "clear", "finish 4", "go", "uart"]
    text = firefly(*shell, "line run owner", *commands)
    assert preserve_lines(child.read_text().splitlines(), text, 4, 4, "inc")
    assert "owner pid=3" in text and "inc pid=4" in text
    assert "product:u16=294" in text and "child:u16=4" in text
    assert "exited pid=4 result=0127" in text and text.endswith("exit 295")
    profile = firefly(*shell, "line run inc 1", "line run alias 2", "profile 40000")
    assert "file=mixed" in profile
    separate = firefly(*shell, "line run alias 9", "line run inc 12", "break-file inc main",
                       "go 40000", "regs 3", "uart")
    assert "file=inc" in separate and "r0=000c" in separate and separate.endswith("exit 64")
    direct = firefly("debug-os", *bindings, parent, "--", "break-file inc @4", "go", "locals 2")
    assert "pid=2 file=inc" in direct and "product:u16=294" in direct
    child.write_text(child.read_text().replace("* 7", "* 6"))
    firefly(*shell, "go", expected=2)
    firefly("debug-shell", "--ro", disk, "--symbols", "absent", parent, "go", expected=2)
    firefly("debug-shell", "--ro", disk, "--symbols", "inc", parent, "go", expected=2)


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        bench(Path(folder))
        family(Path(folder))
    print("Installed debug maps, two-level launches, named buffers, bus readings and saved curves passed.")
