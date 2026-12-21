# Scripted debugger

```sh
mise run run -- debug examples/sort.ff 'break shift' go 'watch data+1' go regs 'mem data 8'
mise run run -- debug examples/metronome.ff 'break beat' go mark 'trace 5' uart restore go uart
```

Each quoted argument is one debugger command. Without commands the debugger prints the initial location. The insertion sort first stops before comparing the insertion pointer. The watch then catches the old first element being copied over the second, before the pointer moves left. In the timer example the checkpoint lets you replay the first interrupt.

| Command | Effect |
| --- | --- |
| `where` | Show the next machine event, cycle, PC and source line when known |
| `regs` | Show the current register bank and flags |
| `break ADDRESS` | Stop before the next fetch at this RAM address |
| `watch ADDRESS` | Stop after a step changes the word at a RAM or device address |
| `clear` | Remove the breakpoint and watch |
| `go [N]` | Run up to N cycles, default 10000 |
| `step` | Advance one cycle, including interrupt entry or idle time |
| `trace N` | List up to 64 consecutive events while advancing |
| `mem ADDRESS N` | Read 1 through 32 words without device side effects |
| `feed TEXT` | Append input bytes to the serial port |
| `uart` | Show accumulated serial output without draining |
| `panel` | Inspect LED exposure |
| `drive` | Show transfer state, sector and completion counters |
| `block N` | Read one media sector in hexadecimal without starting a transfer |
| `mark`, `restore` | Save or restore one machine snapshot |

Use decimal or 0x-prefixed addresses, labels or simple expressions such as `data+1`. Printed addresses and register values are hexadecimal. A trace decodes live RAM. The word `changed` indicates that the opcode or its extension differs from the original image, or lies outside it.

The session keeps one breakpoint and one watch. Setting another of the same kind replaces it. Continuing from a breakpoint allows the stopped instruction to execute once. A watch compares values, so writing an unchanged word does not stop execution. Restoring recovers RAM, CPU state, serial queues, timer, display and complete disk state, while retaining the current breakpoint and watch settings.

Each invocation accepts up to 64 commands and 100000 steps total, including replays. A guest fault returns status 1 if the session ends on it. A deliberate pause or budget boundary in the debugger is a successful inspection.

## Debugging the operating system

```sh
mise run run -- debug-os --quantum 3 examples/os/count.ff examples/os/bounds.ff -- 'catch fault' go 'regs 2' tasks clear go tasks
mise run run -- debug-shell 'line sum 2 3' 'break 1:sum' go regs tasks clear 'catch call' go 'regs 1'
```

For `debug-os`, put the files before a standalone `--` and the debugger commands after it. Use the same `--input` and `--quantum` options as `os`. Both debugging modes accept [disk options](storage.md#keeping-a-volume-across-boots) and never write back to the host image. The `debug-shell` form boots the two built-in user programs with an empty serial queue. Supply input before execution with `line TEXT`, which appends a newline, or `feed TEXT`.

Unqualified symbols refer to the supervisor. Prefix a label or address with a decimal PID and a colon to address a particular user program. For example, `break 1:sum` fires only while PID 1 executes its own sum routine. The location includes the logical PC, PID and source line. Breakpoint confirmations, watches and memory dumps use the corresponding physical addresses. A qualified range must fit entirely inside that task's page.

- `tasks` displays the live task table.
- `regs 2` shows PID 2's live or saved registers.
- `catch call`, `catch timer`, `catch fault` and `catch all` stop immediately after a user trap. `clear` also removes the trap condition.

A trap report gives the cause, PID and saved user PC followed by the current supervisor location. At that boundary the kernel has yet to process the event. In the first example, PID 2 is still listed as ready on the first stop. Once the supervisor handles its invalid write, the second listing shows the fault and the other program's successful exit.

A [spawned task](kernel.md#starting-and-joining-tasks) has no boot-time source map. The trace marks its instructions `dynamic` and decodes them from live RAM. Use numeric addresses such as `break 2:4` after the child has been allocated. A collected slot disappears from `tasks` and cannot be inspected by PID until it is reused. Breakpoints and watches refer to slots and physical addresses, so clear them before reusing a slot for a different program.
