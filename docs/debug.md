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
| `mark`, `restore` | Save or restore one machine snapshot |

Use decimal or 0x-prefixed addresses, labels or simple expressions such as `data+1`. Printed addresses and register values are hexadecimal. A trace decodes live RAM. The word `changed` indicates that the opcode or its extension differs from the original image, or lies outside it.

The session keeps one breakpoint and one watch. Setting another of the same kind replaces it. Continuing from a breakpoint allows the stopped instruction to execute once. A watch compares values, so writing an unchanged word does not stop execution. Restoring recovers RAM, CPU state, serial queues, timer and display, while retaining the current breakpoint and watch settings.

Each invocation accepts up to 64 commands and 100000 steps total, including replays. A guest fault returns status 1 if the session ends on it. A deliberate pause or budget boundary in the debugger is a successful inspection.
