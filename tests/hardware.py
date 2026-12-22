from verify import firefly


def samples(example, *args):
    vcd = firefly("wave", f"examples/{example}.ff", "500", *args)
    yield from parse_vcd(vcd)


def parse_vcd(vcd):
    pins = {}
    state = {}
    timestamp = None
    for line in vcd.splitlines():
        if line.startswith("$var"):
            _, _, width, key, name, _ = line.split()
            pins[key] = (name, int(width))
        elif line.startswith("#"):
            now = int(line[1:])
            if timestamp is not None:
                assert now > timestamp
                for _ in range(timestamp, now):
                    yield state.copy()
            timestamp = now
        elif not line.startswith("$"):
            bits, key = line[1:].split() if line.startswith("b") else (line[0], line[1:])
            name, width = pins[key]
            assert len(bits) == width
            state[name] = int(bits, 2)


def frames(example):
    frame = 0
    energy = [0] * 64
    for pins in samples(example):
        row = pins["rows"]
        if pins["frames"] != frame:
            assert pins["frames"] == frame + 1 and row == 0
            yield energy
            energy = [0] * 64
            frame += 1
        if row:
            assert row & (row - 1) == 0
            for x in range(8):
                if pins["latch"] & (128 >> x):
                    energy[(row.bit_length() - 1) * 8 + x] += 1


def rule30():
    actual = list(frames("rule30"))
    assert len(actual) == 3
    cells = [0, 0, 0, 1, 0, 0, 0, 0]
    for frame in actual:
        expected = []
        for _ in range(8):
            expected.extend(cell * 8 for cell in cells)
            cells = [
                (30 >> (4 * cells[x - 1] + 2 * cells[x] + cells[(x + 1) % 8])) & 1
                for x in range(8)
            ]
        assert frame == expected


def peripherals():
    serial = list(samples("upper", "hello!"))
    data = bytes(
        b["tx_data"] for a, b in zip(serial, serial[1:]) if b["tx_count"] > a["tx_count"]
    )
    assert data == b"HELLO!"
    clock = list(samples("metronome"))
    rising = [
        i for i in range(1, len(clock)) if clock[i]["handler"] and not clock[i-1]["handler"]
    ]
    assert len(rising) == 4
    assert [i - rising[0] for i in rising] == [0, 12, 24, 36]
    lantern, = frames("lantern")
    assert set(lantern) == {0, 13}
    embers, = frames("embers")
    assert set(embers) == {0, 4, 8, 12}


def capture(*args):
    vcd = firefly(*args, "vcd 4096")
    assert vcd.startswith("$timescale")
    samples = list(parse_vcd(vcd))
    assert len(samples[0]) == 32
    assert samples[0]["event"] == samples[0]["bus_kind"] == 0
    for before, after in zip(samples, samples[1:]):
        assert after["cycles"] == before["cycles"] + 1
        assert after["event_pc"] == before["pc"]
        assert after["retired"] == int(after["event"] in (1, 4))
        assert after["origin"] == before["user"] + 2 * before["handler"]
        if after["bus_kind"]:
            assert after["retired"] and after["instruction"] >> 12 in (4, 5, 6, 7, 12)
    return samples


def traps_and_bus():
    log = capture("debug-os", "--quantum", "2", "examples/os/count.ff", "examples/os/bounds.ff", "--")
    assert any(row["event"] == 5 for row in log)
    bad, = [row for row in log if row["event"] == 6]
    assert (bad["detail"], bad["context"], bad["event_pc"], bad["bus_kind"]) == (5, 0x620, 2, 0)
    for row in log:
        if row["event"] == 4:
            assert row["instruction"] == 0x100 + row["detail"]
    assert log[-1]["instruction"] == 0
    log = capture("debug", "examples/metronome.ff")
    assert sum(row["event"] == 3 for row in log) == 4
    assert any(row["event"] == 2 for row in log)
    assert sum(row["bus_kind"] == 2 and row["bus_address"] == 0xFF01 for row in log) == 4


def sector_transfers():
    log = capture("debug-os", "examples/os/boots.ff", "--", "catch call 16", "go")
    assert log[0]["cycles"] > 1000
    commands = [
        i for i, row in enumerate(log)
        if row["bus_kind"] == 2 and row["bus_address"] == 0xFF31
    ]
    assert [log[i]["sector"] for i in commands] == [2, 1]
    for count, i in enumerate(commands):
        transfer = log[i:i + 4]
        assert [row["remaining"] for row in transfer] == [3, 2, 1, 0]
        assert [row["command"] for row in transfer] == [2, 2, 2, 0]
        assert [row["writes"] for row in transfer] == [count] * 3 + [count + 1]
        assert transfer[0]["bus_value"] == 2
    assert log[-1]["writes"] == 2 and log[-1]["tx_count"] == 5


if __name__ == "__main__":
    peripherals()
    rule30()
    traps_and_bus()
    sector_transfers()
    print("VCD serial, interrupt intervals, LED timing, Rule 30, user traps and sector bus timing passed.")
