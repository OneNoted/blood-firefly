from collections import deque
from pathlib import Path
from struct import unpack
from tempfile import TemporaryDirectory

from applications import check_panel
from hardware import parse_vcd
from verify import ROOT, firefly


def level(t, span, points):
    segment, frac = divmod(t, span)
    left = points[segment % len(points)]
    right = points[(segment + 1) % len(points)]
    return int(left + (right - left) * frac / span + 0.5)


def verify_capture(source, signal):
    span, points = signal
    spec = f"{span}:" + ",".join(map(str, points))
    capture = firefly("debug", source, f"signal {spec}", "vcd 4096")
    rows = list(parse_vcd(capture))
    assert rows[-1]["cycles"] < 4096
    pending = duty = charge = start = channel = held = todo = total = lost = 0
    interval = 16
    queue = deque()
    acquired = []
    for t, row in enumerate(rows[1:]):
        assert row["cycles"] == t + 1
        address = row["bus_address"]
        value = row["bus_value"]
        if row["bus_kind"] == 2:
            if address == 0xFF80:
                pending = value
            elif address == 0xFF84:
                channel = value
            elif address == 0xFF85:
                interval = value
            elif address == 0xFF86:
                todo = value
                if todo:
                    start = t
                    held = total = lost = 0
                    queue.clear()
        if row["bus_kind"] == 1 and address == 0xFF88:
            assert value == (queue.popleft() if queue else 65535)
        if t % 64 == 0:
            duty = pending
        pin = int(t % 64 < duty)
        charge += ((pin * 1023 * 65536 - charge) + 64) // 128
        filtered = (charge + 32768) // 65536
        external = level(t, span, points)
        if todo:
            offset = (t - start) % interval
            if offset == 0:
                triangle = min(1023, 8 * (128 - abs(128 - t % 256)))
                held = [filtered, external, pin * 1023, triangle][channel]
            if offset == 3:
                acquired.append(held)
                total += 1
                if len(queue) == 16:
                    lost += 1
                else:
                    queue.append(held)
                if todo != 65535:
                    todo -= 1
        assert (row["pwm_duty"], row["pwm_active"], row["pwm_pin"]) == (pending, duty, pin)
        assert (row["pwm_filter"], row["external"]) == (filtered, external)
        assert (row["adc_input"], row["adc_interval"], row["adc_held"]) == (channel, interval, held)
        assert (row["adc_remaining"], row["adc_count"]) == (todo, len(queue))
        assert (row["adc_total"], row["adc_lost"]) == (total, lost)
    return acquired, lost


def circuits(folder):
    source = "examples/charge.ff"
    actual, lost = verify_capture(source, (47, [100, 888, 14]))
    printed = firefly("run", source, "1800").splitlines()[:-1]
    assert len(printed) == 16 and lost == 0
    assert [int(s, 16) for s in printed] == actual
    probe = folder / "fifo.ff"
    for channel in (1, 2, 3):
        probe.write_text(f"""
    li r0, 17
    sta r0, 0xff80
    li r0, {channel}
    sta r0, 0xff84
    li r0, 4
    sta r0, 0xff85
    li r0, -1
    sta r0, 0xff86
    li r1, 70
settle:
    addi r1, -1
    bne settle
    li r0, 51
    sta r0, 0xff80
    li r1, 30
poll:
    lda r2, 0xff88
    addi r1, -1
    bne poll
    li r0, 0
    sta r0, 0xff86
    halt
""")
        readings, lost = verify_capture(probe, (13, [1, 1000, 512, 333]))
        assert len(readings) > 40 and lost > 10


def scope(disk):
    for interval, spacing, points in [
        (4, 17, [400]),
        (16, 128, [0, 1023]),
        (31, 29, [1000, 700, 500, 300, 10]),
        (512, 1792, [15, 998, 766]),
    ]:
        command = f"run scope {interval}"
        flags = ["--ro", disk, "--signal", f"{spacing}:" + ",".join(map(str, points))]
        capture = firefly(
            "debug-shell", *flags, f"feed {command}", "watch write 0xff86",
            "go 40000", "clear", f"vcd {7 * interval + 100}",
        )
        samples = list(parse_vcd(capture))
        first = samples[0]["cycles"] - 1
        expected = [level(first + i * interval, spacing, points) for i in range(8)]
        reads = [
            row["bus_value"] for row in samples
            if row["bus_kind"] == 1 and row["bus_address"] == 0xFF88
        ]
        assert reads == expected
        height = [7 - code // 128 for code in expected]
        rows = [[0] * 8 for _ in range(8)]
        for x, y in enumerate(height):
            other = height[max(0, x - 1)]
            for index in range(min(y, other), max(y, other) + 1):
                rows[index][x] = 1
        check_panel(firefly("shell", *flags, command), rows)
    assert firefly("shell", "--ro", disk, "run scope 513") == "exit 1"
    for bad in ["12:", "128:1024", "0:512", "1:32,", "4:4,1:0"]:
        firefly("shell", "--signal", bad, "ps", expected=2)


def calibration(disk):
    for target in [0, 1, 201, 512, 732, 999, 1023]:
        result = firefly("shell", "--disk", disk, f"run settle {target}")
        words = unpack("<1024H", disk.read_bytes())
        current = 64 if words[65] > words[1] else 0
        slot = current + 2 + 8 * 6
        assert words[slot:slot + 6] == tuple(b"curve\0")
        bank, count = divmod(words[slot + 6], 32768)
        at = (14 + bank) * 64
        requested, chosen, measured = words[at:at + 3]
        assert requested == target
        assert result == f"PWM={chosen:02X} ADC={measured:03X}"
        assert abs(measured - target) <= 10
        assert count in range(5, 18, 2)
        search = list(zip(words[at + 3:at + count:2], words[at + 4:at + count:2]))
        low, high = 0, 64
        for duty, reading in search:
            assert duty == (low + high) // 2
            assert abs(1023 * duty / 64 - reading) <= 2
            if reading == target:
                assert (duty, reading) == search[-1]
            elif reading < target:
                low = duty + 1
            else:
                high = duty - 1
        assert low > high or search[-1][1] == target
        assert min(search, key=lambda pair: abs(pair[1] - target)) == (chosen, measured)
    snapshot = disk.read_bytes()
    assert firefly("shell", "--ro", disk, "run settle 732") == "exit 65530"
    assert firefly("shell", "--disk", disk, "run settle 1024") == "exit 1"
    assert disk.read_bytes() == snapshot


if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as folder:
        circuits(Path(folder))
        disk = Path(folder) / "bench.img"
        firefly("disk", "new", disk)
        for name in ("scope", "settle"):
            firefly("disk", "install", disk, name, f"examples/wick/{name}.wick")
        scope(disk)
        calibration(disk)
    print("PWM edges, conversion timing, FIFO overflow, four installed scope traces and seven calibration runs passed.")
