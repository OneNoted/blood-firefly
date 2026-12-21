# Firefly instruction set

All registers and memory locations hold unsigned 16-bit words. Addresses count words. RAM spans 0000 through 0fff. Other addresses fault. Boot copies the image to address zero and clears unused memory, PC, flags and registers, except for r6 which starts at 1000. This is the empty stack pointer. The stack grows down. Code and data share writable memory.

A successful instruction costs one cycle, including a two-word instruction or halt. The PC advances by the instruction length before relative branches or link writes. Unmapped reads, writes and fetches and reserved encodings stop the machine without retiring the instruction or modifying registers. A jump to an unmapped address succeeds and the next fetch faults. Arithmetic and address calculations wrap modulo 65536.

## Encoding

The top four bits select the primary operation. D denotes bits 11..9, S bits 8..6, and F bits 3..0. Each unused bit must be zero. Extensions follow the opcode in the next word. All numbers in the table are hexadecimal unless a width is given.

| Primary | Fields | Meaning |
| --- | --- | --- |
| 0 | 0000 or 0001 | halt or nop |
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
