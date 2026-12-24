# The guest kernel

```sh
firefly os --cycles 2000 --quantum 8 --input Hello examples/os/count.ff examples/os/echo.ff
firefly guest kernel
```

The first command launches two guests on one CPU. The counter computes for several quanta before printing its PID while the other task echoes input. The output is `Hel1lo`. The table that follows shows user instruction counts, completed dispatches and timer preemptions. The second command prints the assembly source of the supervisor that runs this experiment.

## Boot and dispatch

The loader assembles the supervisor at physical zero and copies one to four independent program images into the upper half of RAM. It writes the task count and the desired quantum. The CPU then boots normally. Guest code initializes each task's stack, PC, private memory window and scheduling state. Its own stack starts at 0800 and grows down.

| Physical range | Use |
| --- | --- |
| 0000–05ef | Supervisor image |
| 05f0–05f4 | Task count, quantum, shutdown status, table end and idle delay |
| 0600–067f | Four 32-word task records |
| 0680–06bf | Cached disk catalog |
| 06c0–06c7 | Active copy, filename and translated buffer address |
| 06c8–06cc | Four parent links and the dynamic task high-water mark |
| 06cd–06d0 | Current file head, continuation tag, remaining write length and candidate process slot |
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

Unknown services return ffff. All programs share the serial queues. A guest exit value is a word of application data. The CLI exits with 0 when all tasks exit, 1 for an uncollected fault, 2 for invalid input and 3 when the machine budget expires. That budget includes supervisor execution and traps.

## Messages and process inspection

Each task owns a FIFO of four two-word messages in supervisor memory. The kernel supplies the sender's PID. Every possible 16-bit value is a valid payload.

| Call | Inputs | Outputs |
| --- | --- | --- |
| 6, send | r0 destination PID, r1 payload | r0 is zero on delivery, fffe if full, ffff for an invalid, dead or self destination |
| 7, receive | None | r0 payload, r1 sender. Blocks when empty |
| 8, poll | None | As receive, or r0 and r1 both zero if empty |
| 9, query | r0 PID | r0 state, r1 result, r2 completed dispatches, r3 instructions, r4 queued messages. Invalid PID returns ffff in r0 |

State values are 1 for ready, 2 for exited, 3 for faulted and 4 for waiting on a receive. Sending to a waiting task writes the payload and sender directly into its saved registers, then makes the task ready. A full queue leaves all existing messages intact. Senders can retry on their next turn. Receiving from an empty queue with no runnable task or pending deadline produces a deadlock report and CLI status 4.

```sh
firefly os --cycles 5000 --input Firefly examples/os/source.ff examples/os/hex.ff
```

[The reader](../examples/os/source.ff) sends each input byte, including the end marker ffff, to PID 2. [The formatter](../examples/os/hex.ff) blocks for input, emits two hexadecimal digits for each byte and exits with the count. The expected output is `46697265666C79`. Run the formatter alone to inspect a blocked task.

## Sleeping and timeouts

`svc 10` sleeps for at least r0 cycles and returns zero. A zero duration yields. Messages sent to a sleeper stay queued until it receives them. `svc 11` receives with a timeout of r0 cycles. It consumes an available message immediately. Otherwise it waits, returning zero in both r0 and r1 on timeout. A deadline of zero polls. Query states 5 and 6 mean sleeping and waiting with a timeout respectively.

Deadlines use a pair of words, including the high cycle counter at ff17. The guest reads high, low and high again, re-reading the low word if it rolled over. It uses carry and borrow to add a delay and compare the deadline modulo 2³². A timeout is observed during a scheduler scan. A message delivered before that scan wins. A running task can finish its quantum before a waiting one resumes, so this is not a real-time guarantee.

If every live task is blocked and at least one deadline exists, the scheduler uses the shortest remaining interval it observed to arm the timer and executes `wait`. For intervals shorter than four cycles it immediately rescans. An interrupt handler stops the timer and returns control to the scheduler.

```sh
firefly os --cycles 1800 examples/os/alarm.ff examples/os/wait.ff
firefly os --cycles 1200 examples/os/wait.ff
```

With a sender the receiver prints `!`. Alone it times out and prints `?`.

## Portable boot images

```sh
firefly pack --quantum 7 examples/os/source.ff examples/os/hex.ff > boot.hex
firefly run boot.hex --cycles 10000 --input Firefly
```

`pack` writes all 4,096 words of initial RAM in address order, 16 per line. The first words are the instructions printed by `guest kernel` after assembly. Task records are still zero. The loaded machine initializes them during boot. The input string, device state and CPU registers are outside the file. A boot image restarts a system from PC zero.

`run` takes any file whose name ends in `.hex` as an image, also the space-separated output of `asm`. Each word has one to four hexadecimal digits. Separate words with spaces, tabs or line breaks. A short image is zero-filled. Files are limited to 64 KiB. It treats every image as a bare machine and reports the processor's exit status. Use `os` to see per-task results and detect guest deadlock as a separate status.

## Bulk device calls

`svc 12` transmits the low byte of each of r1 words starting at logical address r0. It returns the number written or ffff. The guest driver checks both the complete memory span and available space before transmitting a byte. A zero-length span may begin one word beyond the window.

`svc 13` scans eight consecutive row patterns starting at r0 and captures the resulting display. It returns zero or ffff. The driver blanks before switching rows and holds each row for four cycles. Both calls run in the supervisor with interrupts masked. This simplifies atomic writes but a long transfer can delay other tasks. The longest possible transfer is one 512-word page.

```sh
firefly os --cycles 500 examples/os/signal.ff
```

[The signal task](../examples/os/signal.ff) sends a line and displays a strength meter without accessing any device register directly.

## Measurement services

`svc 23` requests a PWM duty of r0 cycles in a period of 64. It returns zero on success or ffff if the duty exceeds 64. A duty change takes effect at the next period boundary.

`svc 24` collects eight samples into consecutive words at r0. Set r1 to channel 0–3 and r2 to an interval of 4–512 cycles. The kernel checks the full user span, both settings and converter availability before changing any register. An invalid request or busy converter returns ffff. Otherwise the driver waits for the burst to finish, drains the FIFO and returns 8. The longest burst takes 3588 cycles plus setup, polling and copying. Other tasks wait during this service. The [device map](devices.md#pwm-and-sampling) describes the channels and conversion timing.

## Plotter services

`svc 25` accepts a user buffer address in r0 and a command count of 1–32 in r1. Each word supplies the five [pin bits](devices.md#plotter) for one pulse. A word of 17 steps right with the pen down. A word of 4 moves down with the pen up. A word of 16 sets a dot without stepping.

The driver checks the entire span and all words first. An invalid request returns ffff without touching the device. Otherwise the driver clears the fault latch, runs every pulse with interrupts masked, raises the pen and returns the fault mask. It continues through a travel stop. Completed steps remain in effect. The next valid call starts with fresh fault bits. Cumulative move and miss counters survive.

`svc 26` returns the current X coordinate in the low byte and Y in the high byte. Another task can move the head before the caller runs again. The [vector application](plotter.md) assumes a single writer.

## File services

A fresh boot includes a formatted, volatile [volume](storage.md). The first valid file request loads both catalog sectors through the [disk controller](devices.md#sector-controller). The guest chooses the newer generation, validates names and lengths and caches the chosen catalog in supervisor RAM. Later calls share the cache. To see the seven-slot scan on an empty volume, run `firefly os --cycles 5000 examples/os/directory.ff`.

| Call | Inputs | Success in r0 |
| --- | --- | --- |
| 14, read file | r0 name address, r1 destination address, r2 capacity of 0–64 words | Word count, including zero for an empty file |
| 15, list slot | r0 slot 0–6, r1 destination for seven words | Total word count of the named file |
| 20, long read | Same as 14 with capacity up to 448 words | Word count |

Names are NUL-terminated sequences of one to six visible ASCII words. The terminator must fit in the task's page. A list operation writes six name words with zero padding followed by a zero. A read validates the entire declared span, then verifies the checksum and trailing padding before copying any words. Only the file contents are copied.

Read and list return ffff for invalid arguments, fffe for a missing name, empty slot or continuation slot, fffc for insufficient destination space and fffb for a damaged volume or payload. Programs can branch with `cmpi r0, 448` and `bhi error` to distinguish errors from lengths. A multi-sector read verifies every piece first, then reads them again to fill the destination. A damaged final sector leaves the entire destination untouched.

| Call | Inputs | Success in r0 |
| --- | --- | --- |
| 16, put file | r0 name address, r1 source address, r2 length of 0–64 words | Word count written |
| 17, remove file | r0 name address | Zero |
| 21, long put | Same as 16 with a length up to 448 words | Word count written |

Writing replaces a whole file. Creation takes the lowest free slot. A replacement can reuse its own slots even when the disk is full. A request requiring more space than is available returns fffd before any disk write. All three calls return fffa if write protection is active. Only the name is used for removal. A missing file returns fffe.

Each call runs to completion in the supervisor. There is no implicit lock across multiple calls. Two tasks performing a read followed by a write can observe the same initial value. Use IPC to assign a single task responsibility for updating shared application state.

```sh
firefly debug-os examples/os/boots.ff -- 'watch 0xff36' go drive go drive go tasks uart
```

[The counter](../examples/os/boots.ff) reads a single word, adds one, writes the updated value and prints four hexadecimal digits. The first watch stop shows a completed data write to sector 2. At the second stop the directory write to sector 1 has made this value visible on a new boot.

## Starting and joining tasks

```sh
firefly os --cycles 8000 examples/os/duet.ff
firefly debug-os examples/os/duet.ff -- 'catch call' go go clear 'break 2:4' go tasks 'regs 2' clear go uart
```

[The duet](../examples/os/duet.ff) starts a child with the number 21. The child prints `=` and exits with twice its argument. Its parent collects 42 and prints that value as an ASCII character. The combined output is `=*`. The debugger stops after the child has printed, while its parent is blocked in a join.

| Call | Inputs | Outputs |
| --- | --- | --- |
| 18, spawn | r0 source address, r1 word count, r2 argument | r0 child PID, ffff for an invalid span, fffe when no slot is free |
| 19, join | r0 child PID | r0 result, r1 state (2 exited, 3 faulted). Invalid joins return ffff and zero respectively |
| 22, launch | r0 file name address, r1 argument | r0 child PID, ffff invalid name, fffe missing file, fffd no window, fffb damaged file or volume, fff9 invalid application |

Launch reserves a free page while it checks each sector and loads up to 446 program words. The kernel strips the two-word header. It publishes the PID only after the payload is complete. A failed transfer cannot yield a runnable child. Programs installed on read-only disks can run normally.

For spawn, the supervisor copies 1–512 words of the caller's memory into a fresh user window starting at logical zero. It clears the rest of the window, the record and mailbox, sets r6 to 512 and starts execution with the argument in r0 and the parent PID in r1. Other registers, PC and flags start at zero. Use relative branches or assemble code for a zero origin. Copying does not relocate absolute addresses.

Only a direct parent can collect a child. Join waits if necessary, leaving other tasks runnable. The waiting parent's state is 7 and senders can still queue messages to it. An exit word may be ffff, so check r1 before interpreting the result. A collected child fault is handled and the OS can exit normally. An uncollected fault still makes the OS fail.

The four windows include the boot tasks. Only a collected slot can be reused. Messages keep the numeric sender PID from delivery even after its slot is reused. If a parent exits first, its children finish independently and remain in the final task table. Reusing the parent's old PID gives no right to collect them. Querying a collected slot before reuse returns ffff.
