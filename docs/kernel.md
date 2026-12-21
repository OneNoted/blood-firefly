# The guest kernel

```sh
mise run run -- os 2000 --quantum 8 --input Hello examples/os/count.ff examples/os/echo.ff
mise run run -- kernel
```

The first command launches two guests on one CPU. The counter computes for several quanta before printing its PID while the other task echoes input. The output is `Hel1lo`. The table that follows shows user instruction counts, completed dispatches and timer preemptions. The second command prints the assembly source of the supervisor that runs this experiment.

## Boot and dispatch

The loader assembles the supervisor at physical zero and copies one to four independent program images into the upper half of RAM. It writes the task count and the desired quantum. The CPU then boots normally. Guest code initializes each task's stack, PC, private memory window and scheduling state. Its own stack starts at 0800 and grows down.

| Physical range | Use |
| --- | --- |
| 0000–05ef | Supervisor image |
| 05f0–05f3 | Task count, quantum, shutdown status and table end |
| 0600–067f | Four 32-word task records |
| 0800–0fff | Four 512-word user windows in argument order |

User programs assemble at zero and start with r6 at 0200. Code, stack and writable data share the window. Keep space for the stack when laying out the program. The CPU checks logical addresses on every fetch, load and store. A fault ends just that task. The [instruction set](isa.md#protected-execution) describes the context and fault codes. Try `examples/os/bounds.ff` alongside a normal program.

The kernel scans the task table cyclically after every trap. It arms a timer before `enter`, allowing two extra cycles for the timer store and the entry itself. The default quantum is 32 user instructions. The CLI accepts 1 through 65533. A pending timer returns control before another user instruction can run. Calls also hand control back to the scheduler. No task needs to cooperate to give others a turn.

## Calls

PIDs start at 1. Issue `svc` with the decimal number below. Unless stated otherwise, the result replaces r0. Other registers and user flags survive.

| Number | Service | Behavior |
| --- | --- | --- |
| 0 | Exit | Terminate with the value in r0 |
| 1 | Write | Transmit the low byte of r0. Return zero or ffff if full |
| 2 | Read | Take a serial byte. Return ffff if empty |
| 3 | Yield | Return zero |
| 4 | Identity | Return the calling PID |
| 5 | Time | Read the low 16 bits of the cycle counter during service |

Unknown services return ffff. All programs share the serial queues. A guest exit value is a word of application data. The CLI exits with 0 when all tasks exit, 1 for a fault, 2 for invalid input and 3 when the machine budget expires. That budget includes supervisor execution and traps.

## Messages and process inspection

Each task owns a FIFO of four two-word messages in supervisor memory. The kernel supplies the sender's PID. Every possible 16-bit value is a valid payload.

| Call | Inputs | Outputs |
| --- | --- | --- |
| 6, send | r0 destination PID, r1 payload | r0 is zero on delivery, fffe if full, ffff for an invalid, dead or self destination |
| 7, receive | None | r0 payload, r1 sender. Blocks when empty |
| 8, poll | None | As receive, or r0 and r1 both zero if empty |
| 9, query | r0 PID | r0 state, r1 result, r2 completed dispatches, r3 instructions, r4 queued messages. Invalid PID returns ffff in r0 |

State values are 1 for ready, 2 for exited, 3 for faulted and 4 for waiting on a receive. Sending to a waiting task writes the payload and sender directly into its saved registers, then makes the task ready. A full queue leaves all existing messages intact. Senders can retry on their next turn. Receiving from an empty queue with no other runnable task produces a deadlock report and CLI status 4.

```sh
mise run run -- os 5000 --input Firefly examples/os/source.ff examples/os/hex.ff
```

[The reader](../examples/os/source.ff) sends each input byte, including the end marker ffff, to PID 2. [The formatter](../examples/os/hex.ff) blocks for input, emits two hexadecimal digits for each byte and exits with the count. The expected output is `46697265666C79`. Run the formatter alone to inspect a blocked task.
