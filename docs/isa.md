# Firefly instruction set

All registers and memory locations hold unsigned 16-bit words. Addresses count words. RAM spans 0000 through 0fff. See the [device map](devices.md) for I/O above RAM. Unmapped addresses fault. Boot copies the image to address zero and clears unused memory, PC, flags and registers, except for r6 which starts at 1000. This is the empty stack pointer. The stack grows down. Code and data share writable memory.

A successful instruction costs one cycle, including a two-word instruction or halt. The PC advances by the instruction length before relative branches or link writes. Unmapped reads, writes and fetches and reserved encodings stop the machine without retiring the instruction or modifying registers. A jump to an unmapped address succeeds and the next fetch faults. Arithmetic and address calculations wrap modulo 65536.

## Encoding

The top four bits select the primary operation. D denotes bits 11..9, S bits 8..6, and F bits 3..0. Each unused bit must be zero. Extensions follow the opcode in the next word. All numbers in the table are hexadecimal unless a width is given.

| Primary | Fields | Meaning |
| --- | --- | --- |
| 0 | 0000 through 0005 | halt, nop, ei, di, iret or wait. See [interrupts](devices.md#periodic-timer) |
| 1 | D, S, F | ALU with rD and rS |
| 2 | D, extension | li rD, literal |
| 3 | D, signed 9-bit | addi rD, displacement |
| 4, 5 | D, S, signed 6-bit | ld or st rD, rS, displacement |
| 6, 7 | D, extension | lda or sta rD, address |
| 8 | bits 11..8, signed 8-bit | conditional branch relative to following PC |
| 9, a | unsigned 12-bit | jmp or call address. Call saves following PC in r7 |
| b | D | jr rD. Return with jr r7 |
| c | D, bit 0 | push (0) or pop (1). Push reads the old register before decrementing r6. Pop into r6 is reserved |
| e | D, F, extension | ALU with immediate operand. F = 0 or d is reserved |

## Arithmetic

In order from F = 0 through f, the functions are mov, add, sub, cmp, and, or, xor, shl, shr, sar, mul, adc, sbc, not, rol and ror. The first operand receives the result except for cmp, which sets flags like sub. Mov copies the right operand and not complements it. Mul is unsigned. Sar replicates the sign bit. All shifts and rotates use only the low four bits of the count. A count of zero preserves flags and value.

Flag bits 0 through 3 are zero (Z), negative (N), carry (C) and signed overflow (V). Mov and non-ALU instructions preserve flags, except addi which behaves like add. Other ALU results set Z for zero and N from bit 15. Add and subtract set V on signed overflow. Addition and multiplication set C for an unsigned result above ffff. Subtraction sets C for **no borrow**. Adc adds C and sbc subtracts 1 − C. Shifts and rotates copy the last displaced bit into C. Unused result flags clear.

| Code | Mnemonic | Test | Code | Mnemonic | Test |
| --- | --- | --- | --- | --- | --- |
| 0 | bra | always | 8 | bvc | !V |
| 1 | beq | Z | 9 | blt | N ≠ V |
| 2 | bne | !Z | a | bge | N = V |
| 3 | bcs | C | b | ble | Z or N ≠ V |
| 4 | bcc | !C | c | bgt | !Z and N = V |
| 5 | bmi | N | d | bls | !C or Z |
| 6 | bpl | !N | e | bhi | C and !Z |
| 7 | bvs | V | f | | reserved |

## Assembly

Use one operation per line, lower-case mnemonics, registers r0 through r7 and commas between operands. A label ends in a colon and may share a line with an operation. Symbols are case sensitive and contain up to 64 ASCII letters, digits or underscores, starting with a letter or underscore. A semicolon starts an end-of-line remark.

Operands accept decimal, 0x hexadecimal and 0b binary integers or symbols. You may negate the first term, add or subtract one other term and use forward references for instruction operands and emitted data. Values range from −32768 through 65535. Signed fields check the mathematical value before encoding. The assembler treats a branch operand as the destination address and checks its displacement from the following word (−128 through +127). Jump, call and branch targets must lie in RAM.

- `.equ LIMIT, 16` defines a constant.
- `.org 0x100` advances the cursor, filling gaps before subsequent data with zero.
- `.word 1, -2, start` emits one word per expression.
- `.fill 32, 0` repeats a word a positive number of times.

Define symbols before using them in a constant, origin or fill count. The image may occupy all of RAM. Assembly and hexadecimal input files must be regular UTF-8 files of at most 64 KiB. A leading UTF-8 signature is optional and counts toward that limit. The assembler permits 1024 bytes per line. A malformed sequence is reported at its zero-based byte offset.

Use `ret` for `jr r7`. The two-word immediate mnemonics for arithmetic and logic are addw, subi, cmpi, andi, ori, xori, shli, shri, sari, muli, adci, sbci, roli and rori. Use `addi r0, -1` for a compact signed addend (−256 through +255), or `addw r0, 0xffff` for a full word. Indexed operands look like `ld r0, r1, -2` and take offsets from −32 through +31.

## Protected execution

Two additional instruction forms support a guest supervisor.

| Primary | Fields | Meaning |
| --- | --- | --- |
| 0 | 0100 through 01ff | `svc n` traps to the supervisor with an 8-bit call number |
| d | D | `enter rD` dispatches a user context at the physical address in rD |

`enter` requires a masked supervisor outside an interrupt handler. It saves the complete supervisor register bank and the following PC in the CPU, then restores a user bank from 16 aligned words in physical 0000–07ff. The descriptor must specify a nonempty window wholly contained in 0800–0fff. All addresses in the user program are relative to the window. An address must be smaller than its size, even for an instruction extension or a stack access. The supervisor can use all of RAM and the device registers.

| Decimal offset | Contents |
| --- | --- |
| 0–7 | r0–r7 |
| 8 | Logical PC |
| 9 | Flags, low four bits |
| 10, 11 | Physical base and word count |
| 12, 13 | Last trap cause and detail |
| 14, 15 | Retired user instructions and completed dispatches, modulo 65536 |

Every trap writes back the user bank and restores the suspended supervisor immediately after `enter`. Cause 1 is a completed system call. Detail holds the call number and PC points past the call. Cause 2 is a pending timer before the next instruction. It leaves the request pending for the supervisor to acknowledge or reload. Cause 3 is a fault. Details 1 through 5 mean illegal instruction, privileged instruction, invalid fetch, invalid read and invalid write respectively. The saved PC identifies the faulting instruction.

A timer or fault trap takes one cycle and retires no user instruction. Timer delivery in user mode is automatic, regardless of the supervisor mask. Only the supervisor can halt, mask interrupts, sleep, return from interrupts or enter user mode. Only a user can issue `svc`. Invalid supervisor operations stop the machine.

[The monitor example](../examples/monitor.ff) launches the same user context twice, prints a byte on each trap and halts. Run it with `mise run run -- run examples/monitor.ff`.

## Text data

`.ascii "ready"` emits five words containing the corresponding byte values. `.asciz "ready"` emits the same data followed by zero. Quoted strings may contain printable ASCII, even commas, colons and semicolons. Use `\n`, `\r`, `\t`, `\0`, `\\`, `\"` or `\xNN` for line feed, carriage return, tab, zero, backslash, double quote or an arbitrary byte. Put one string per directive. A zero-length `.ascii` emits nothing. See [the greeting loop](../examples/greeting.ff) for a zero-terminated serial message.
