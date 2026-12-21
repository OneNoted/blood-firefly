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

A cycle can retire an instruction, enter an interrupt or pass in a wait state. The timer decrements at the end of each cycle, including the store that sets the period. Expiry reloads the period and latches one pending request. Missed expiries accumulate even when masked. The next cycle with both pending and enabled saves PC and flags in a single hardware frame, disables interrupts, cancels any wait and jumps to the handler. That cycle executes no instruction.

Use `ei` and `di` to enable and disable delivery. The CPU boots masked. The `wait` instruction advances the PC and then sleeps until interrupt entry, so it faults if interrupts are masked. The handler shares all general registers with interrupted code. Save any scratch registers you want to preserve. Acknowledge before `iret` or the timer can fire again immediately. Return restores the saved PC and flags and enables interrupts. Nested enable and return outside an interrupt are faults.

```sh
mise run run -- run examples/metronome.ff 100
```

The [metronome](../examples/metronome.ff) waits for four interrupts, printing a period on each beat. Its 12-cycle interval leaves enough time to return from the handler and test the loop counter.
