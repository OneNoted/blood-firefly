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
