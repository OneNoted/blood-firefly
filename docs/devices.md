# Firefly bus

Firefly routes loads and stores above RAM to individual devices. Instruction fetch is always limited to RAM. Unsupported addresses and attempts to write read-only registers fault before the instruction retires. Stack operations use the same bus. The Blood function `peek` inspects a register without consuming data.

## Serial port

| Address | Access | Meaning |
| --- | --- | --- |
| ff00 | R | Bit 0 means at least one byte is ready, bit 1 means room to send |
| ff01 | R/W | Read and consume the next unsigned byte, or ffff if empty. Write the low eight bits |
| ff02 | R | Unread byte count |
| ff03 | R | Undrained output byte count |

Each direction holds 4,096 bytes. The CLI preloads a UTF-8 argument and prints transmitted bytes before the final CPU state. Only printable ASCII and line feed are displayed directly. Other bytes are shown as `\xNN`. A full transmit buffer faults on further writes. Library callers can use `feed` and `drain` between time slices to supply more input and recover the exact output bytes.

```sh
mise run run -- run examples/upper.ff 250 'Hello, world!'
```

The [uppercase loop](../examples/upper.ff) polls the receiver and transforms ASCII letters with unsigned comparisons. Transmission takes effect immediately on each successful store. There is no host terminal, baud-rate delay or automatic echo.

## Periodic timer

| Address | Access | Meaning |
| --- | --- | --- |
| ff10 | R/W | Set period, reload countdown and clear pending. Zero stops it |
| ff11 | R | Cycles to next expiry, zero when stopped |
| ff12 | R/W | Pending bit. Write bit 0 set to acknowledge |
| ff13 | R/W | Interrupt handler address in RAM, initially 0000 |
| ff14 | R | Low 16 bits of completed cycles |
| ff15 | R | Low 16 bits of expiries while already pending |
| ff16 | R | Low 16 bits of interrupt entries |
| ff17 | R | Bits 16–31 of completed cycles |

A cycle can retire an instruction, enter an interrupt or pass in a wait state. The timer decrements at the end of each cycle, including the store that sets the period. Expiry reloads the period and latches one pending request. Missed expiries accumulate even when masked. The next cycle with both pending and enabled saves PC and flags in a single hardware frame, disables interrupts, cancels any wait and jumps to the handler. That cycle executes no instruction.

Use `ei` and `di` to enable and disable delivery. The CPU boots masked. The `wait` instruction advances the PC and then sleeps until interrupt entry, so it faults if interrupts are masked. The handler shares all general registers with interrupted code. Save any scratch registers you want to preserve. Acknowledge before `iret` or the timer can fire again immediately. Return restores the saved PC and flags and enables interrupts. Nested enable and return outside an interrupt are faults.

```sh
mise run run -- run examples/metronome.ff 100
```

The [metronome](../examples/metronome.ff) waits for four interrupts, printing a period on each beat. Its 12-cycle interval leaves enough time to return from the handler and test the loop counter.

## Multiplexed display

| Address | Access | Meaning |
| --- | --- | --- |
| ff20 | R/W | One-hot row mask, bit 0 at the top. Zero blanks the panel |
| ff21 | R/W | Shift register, low byte only. Bit 7 is the leftmost column |
| ff22 | R/W | Read the output latch. Write 1 to copy the shift register into it |
| ff23 | R/W | Read captured frame count. Write 1 while blank to capture a frame |
| ff24 | R | Total unsafe transitions |
| ff25 | R | Duration in cycles of the last captured frame |

Readback counters expose their low 16 bits. A row mask with multiple bits or bits above bit 7 faults. Latch and capture reject strobe values other than 1. Capturing with a row still selected faults, even if its columns are dark.

A row is driven from the start of the selecting store cycle to the start of the next row change. Blanking stops illumination. Changing the shift register alone does not affect output. Changing latched data while enabled, or switching directly between active rows, counts as an unsafe edge. The simulator measures the driven values exactly, without trying to estimate analog ghosting.

```sh
mise run run -- panel examples/lantern.ff 250
mise run run -- panel examples/embers.ff 400
```

The [lantern](../examples/lantern.ff) uses an interrupt every 20 cycles. It blanks the previous row, acknowledges, fetches and latches new data, then selects the next row. Each row is active for 13 cycles. A ninth interrupt blanks the last row and captures the image.

The [embers](../examples/embers.ff) example uses bit planes. Each pass selects every row for four cycles. The low plane runs once and the high plane twice, so individual LEDs are on for 0, 4, 8 or 12 cycles. Vary either plane to change brightness.

The `panel` command displays the last capture or, before the first capture, the current exposure. The brightest character represents the longest row dwell. All rows use that same scale to reveal uneven timing. The header reports the frame number, total interval including blank cycles, unsafe edges in the interval and dwell for each row. The library stores exact pixel on-times in `Frame.energy`, in row-major order. Capturing starts a fresh interval and keeps just the previous frame.

## Logic analyzer

```sh
mise run run -- wave examples/rule30.ff 500 > rule30.vcd
```

Open the file in a Value Change Dump viewer or inspect it as text. The command accepts 1–4096 cycles, writes VCD to standard output and reports the final state on standard error. Each nominal nanosecond represents one simulated cycle. Timestamp zero holds initial values. Changes appear immediately after each step with a closing timestamp one tick after the final step. The difference between row selection and blanking timestamps gives dwell in cycles.

The ten signals cover the active row, shift byte, latch byte, captured frame count, timer pending, interrupt handler active, CPU waiting, consumed input count, output count and most recent output byte. The counters distinguish consecutive writes of identical bytes.

[Rule 30](../examples/rule30.ff) starts with one lit cell on a circular row. Each cell's next value is its left neighbor XOR the OR of itself and its right neighbor. Duplicating the byte in both halves of a word makes a 16-bit rotate act as two circular 8-bit shifts. The guest computes the next generation while the current row is lit. The VCD preserves all 24 generations across three frames. The independent Python check in `tests/hardware.py` reconstructs them from row and column transitions and compares them with a truth table.

## Sector controller

The block device has 16 sectors of 64 words each, for 2,048 bytes of media. It transfers one whole sector between the media and a shared staging window. A transfer completes at the end of the fourth cycle including the command store. Until then a read leaves all previous staging words visible and a write leaves the old sector intact. Restarting a drive preserves only completed media contents and the write-protect setting.

| Address | Access | Meaning |
| --- | --- | --- |
| ff30 | R/W | Select sector 0–15 |
| ff31 | R/W | Command 1 reads, 2 writes. Reads as zero when idle |
| ff32 | R | Bit 0 busy, bit 1 write-protected |
| ff33, ff34 | R | Sector count and words per sector |
| ff35, ff36 | R | Completed reads and writes modulo 65536 |
| ff40–ff7f | R/W | Staging buffer |

Invalid sector numbers and commands fault. A write command against protected media or a controller write during a transfer also faults. The CPU never fetches code from the staging buffer. User tasks must use kernel services.

```sh
mise run run -- debug examples/sector.ff 'watch 0xff31' go drive go drive 'block 15' clear go uart
```

[The sector test](../examples/sector.ff) writes a string to sector 15, clears its first staged word, reads the sector and transmits the recovered data. Watch the command register to distinguish submission from completion. The debugger's `drive` command reports controller status and `block N` dumps a sector without starting a transfer.

## PWM and sampling

| Address | Access | Meaning |
| --- | --- | --- |
| ff80 | R/W | Requested duty, 0–64 cycles |
| ff81 | R | Duty latched at the most recent period boundary |
| ff82 | R | Output pin in the last completed cycle, 0 or 1 |
| ff83 | R | Filtered pin level, 0–1023 |
| ff84 | R/W | Channel, 0 filter, 1 external, 2 pin, 3 test triangle |
| ff85 | R/W | Interval between sample starts, 4–65535 cycles, initially 16 |
| ff86 | R/W | Write a burst length 1–16, ffff for continuous acquisition or zero to stop. Read the remaining count or ffff while continuous |
| ff87 | R | Number of queued samples, 0–16 |
| ff88 | R | Consume the oldest sample, ffff if empty |
| ff89 | R | Low 16 bits of samples dropped since the last start |
| ff8a | R | Low 16 bits of completed conversions including dropped samples |
| ff8b | R | Most recent external input, 0–1023 |

Number cycles from zero. The first cycle of each 64-cycle period applies the most recent requested duty, including a write during that cycle. The pin is high when the cycle within the period is less than the active duty. A zero duty leaves it low. Full duty holds it high.

The filter uses a charge q, initially zero, with 65536 units per converter count. Once per cycle, set q to the integer part of `(127 × q + target + 64) / 128` where target is 67043328 for a high pin and zero otherwise. The filtered code is q divided by 65536, rounded to nearest with ties going up.

Conversion starts in the command cycle after that cycle's PWM and filter update. Channel 2 maps low and high to 0 and 1023. For channel 3 let p be the cycle modulo 256. The test code is `min(1023, 8 × min(p, 256 − p))`. The [measurement bench](lab.md) explains how to supply channel 1.

The converter holds its sampled code until the end of the fourth cycle including the trigger cycle. A burst of N codes with interval P completes in `4 + (N − 1) × P` cycles. A FIFO read before completion on that same cycle consumes only a previous result. A full FIFO drops the new code and increments the loss count. A stop cancels pending conversions and retains completed data. Starting an idle converter empties the queue and clears the counters. Changing the channel, interval or starting again while busy faults. The PWM control remains writable during sampling.

## Plotter

The [plotter lab](plotter.md) starts at column 0, row 0 with the pen up and all pins low. The origin is at the top left. One successful positive X step moves right and one positive Y step moves down. Both can occur on the same cycle.

| Address | Access | Meaning |
| --- | --- | --- |
| ff90 | R/W | Bit 0 X step, bit 1 negative X, bit 2 Y step, bit 3 negative Y, bit 4 pen down |
| ff91 | R | Y in the high byte, X in the low byte |
| ff92 | R | Bits 0–3 indicate X=0, X=31, Y=0 and Y=31 |
| ff93 | R/W | Sticky faults. Write one to clear each selected bit |
| ff94 | R | Low 16 bits of rejected axis steps |
| ff95 | R | Low 16 bits of completed axis steps |
| ff96 | R | Distinct points inked, 0–1024 |
| ff97 | R/W | Row selector, 0–31 |
| ff98 | R | Columns 0–15 of the selected row, leftmost bit first |
| ff99 | R | Columns 16–31 in the same order |
| ff9a | R/W | Write 1 to clear ink with the pen up and both step pins low. Reads zero |

A rising step pin requests motion. Direction must have been stable for at least two cycles. Allow at least two cycles after a falling edge and six after any rising edge, including a rejected one. A step at cycle 10 may be followed by a fall at 14 and another rise at 16. Holding a step pin high has no further effect.

Timing faults occupy bits 0 and 1 for X and Y direction setup, bits 2 and 3 for low time or rising-edge spacing. Either timing violation suppresses travel on that axis. Otherwise a step past the boundary sets bit 4 for X or bit 5 for Y and leaves that axis at the stop. Each rejected axis increments the miss count once, even if it violates several timing rules.

Lowering the pen inks the starting point. With the pen down, every pin write also inks the final point after both axes have been evaluated. Raising the pen and moving in the same write leaves no ink. Clearing removes the marks without moving the head or resetting faults and counters. Invalid fields, reserved bits and a clear while the pen or a step pin is active are bus errors.
