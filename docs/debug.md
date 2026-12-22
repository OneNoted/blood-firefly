# Debugger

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
| `watch read ADDRESS` | Stop after a data read from the given physical location |
| `watch write ADDRESS` | Stop after a data write, even if the value is unchanged |
| `watch access ADDRESS` | Stop on a read or a write |
| `clear` | Remove the breakpoint, watch and trap condition |
| `go [N]` | Run up to N cycles, default 10000 |
| `step` | Advance one cycle, including interrupt entry or idle time |
| `trace N` | List up to 64 consecutive events while advancing |
| `mem ADDRESS N` | Read 1 through 32 words without device side effects |
| `feed TEXT` | Append input bytes to the serial port |
| `uart` | Show accumulated serial output without draining |
| `panel` | Inspect LED exposure |
| `plotter` | Show head position, pins, limits, fault bits and motion totals |
| `paper` | Inspect the [plotter sheet](plotter.md) as text |
| `pbm` | Export the current sheet as a plain bitmap, final scripted command only |
| `analog` | Read PWM state, converter settings, counters and queued codes without advancing |
| `signal P:L0,L1,...` | Start a new [external input waveform](lab.md#choose-a-waveform) on the next cycle |
| `drive` | Show transfer state, sector and completion counters |
| `block N` | Read one media sector in hexadecimal without starting a transfer |
| `mark`, `restore` | Save or restore one machine snapshot |

Use decimal or 0x-prefixed addresses, labels or simple expressions such as `data+1`. Printed addresses and register values are hexadecimal. A trace decodes live RAM. The word `changed` indicates that the opcode or its extension differs from the original image, or lies outside it.

The session keeps one breakpoint and one watch. Setting another of the same kind replaces it. Continuing from a breakpoint allows the stopped instruction to execute once. The plain `watch ADDRESS` form compares values, so writing an unchanged word does not stop execution. Restoring recovers RAM, CPU state, serial queues, timer, display and complete disk state, while retaining the current breakpoint and watch settings.

Each invocation accepts up to 64 command arguments and 100000 steps total, including replays. A guest fault returns status 1 if the session ends on it. A deliberate pause or budget boundary in the debugger is a successful inspection.

## Reverse execution

Start recording before the part you want to examine. A reverse stop restores the entire machine to the start of the selected cycle. In this example the first word of the sort table still holds `000a` when `last write` stops. One step later it holds `ff91`.

```sh
mise run run -- debug examples/sort.ff record 'go 120' history 'last write data' 'mem data 2' step 'mem data 2' 'past 3'
mise run run -- debug-os examples/os/bounds.ff -- record go 'last fault 5' 'regs 1'
mise run run -- debug-os --input abc examples/wick/stream.wick examples/wick/meter.wick -- record 'break 2:@15' go 'previous 2' 'previous 2' 'locals 2'
```

| Command | Effect |
| --- | --- |
| `record` | Start recording or report the current window if already active |
| `history` | Show the oldest available cycle, current cycle, segment count and spent budget |
| `past N` | List up to 64 recorded cycles in chronological order without moving |
| `back [N]` | Move back N cycles, default one |
| `rewind CYCLE` | Move to an earlier absolute cycle, in decimal |
| `last pc ADDRESS` | Stop before the last execution or guest fault at an instruction |
| `last read ADDRESS`, `last write ADDRESS`, `last access ADDRESS` | Find a data transfer, including device access and stores that left the value unchanged |
| `last call [N]`, `last fault [N]`, `last timer`, `last all` | Find a guest trap, optionally by service or fault number |
| `last irq` | Find a supervisor interrupt entry |
| `previous PID` | Step to the beginning of the previous recorded Wick source visit |
| `last file NAME ADDRESS` | Find a registered application by logical PC, symbol or `@LINE`, even after collection |
| `record off` | Release the rolling history |

A forward watch reports the result of a transfer. A reverse search reports the recorded value and stops before the instruction. This lets you inspect a receive queue before a destructive read or check which register supplied a store. Each reverse move discards the later path. Run forward again to reconstruct it, or change the input to explore another outcome. Existing forward stop rules stay active. A failed search leaves the machine in place.

### Source visits

While a task is executing a Wick line, `previous PID` skips the rest of that visit, then finds the earliest retained instruction of the preceding visit. A backward jump begins a new visit even within one line. The search follows calls and skips compiler setup, teardown, runtime helpers and other tasks. If the task is suspended, the search starts with its most recent executed line. A PID address belongs to the current process instance. To reenter a collected application, use `last file` with [registered symbols](debug.md#following-an-installed-program).

```sh
mise run run -- disk new reverse.img
mise run run -- disk install reverse.img bands examples/wick/bands.wick
mise run run -- debug-shell --disk reverse.img --signal 128:0,1023 --symbols bands examples/wick/bands.wick 'feed run bands 32' record 'go 30000' history modules 'last file bands @33' 'buffer 3:record' 'previous 3' 'locals 3' 'last write 0xff31' drive step drive 'go 10' drive 'back 8' drive
```

Here the program has finished, its page has been collected and the shell has stopped. The file lookup brings back the process just before the display call. The preceding line shows the saved record length. Searching for the final command to the disk controller and stepping forward shows a write with three cycles remaining. After ten more cycles that transfer has committed. Going back eight leaves one cycle on the controller. All writes stay in the debugger's copy of the drive.

### History limits

The recorder keeps at most eight segments of up to 512 cycles each. Input, signal changes and publication of a new child start a new segment. Multiple changes at one cycle keep the latest configuration for that cycle. Older segments fall out as new ones arrive. Check `history` for the actual window.

Restoring a manual mark starts fresh history at that snapshot if recording is active. A reverse move replays from the nearest retained checkpoint for up to 511 cycles. Actual replay work counts toward the 100000-cycle session budget. Moving backward never refunds time already spent. Stepping, profiling and waveform capture all feed the same history.

## Live sessions

Append `-i` to a bare, OS or shell debug command. The debugger runs any earlier command arguments and continues from that exact machine state. A terminal shows a `debug>` prompt. A pipe receives only command output. Use `help` for the command list and `quit` or end of input to stop.

```sh
mise run run -- debug examples/sort.ff 'break shift' go -i
mise run run -- debug-shell attach -i
```

`attach` makes a read from an empty serial queue stall until you provide more input. At the second prompt, try `go`, `line sum 2 3`, `go` and `uart`. The guest waits for another command after printing 5. Use `eof` and `go` to let the shell finish. Guest input goes through `feed TEXT` or `line TEXT`. The debugger does not automatically forward its own command stream.

Input accepts LF, CR or CRLF and a final line without a terminator. Up to 256 additional commands can be read, with a 1024-byte line limit and 64 KiB total. Errors print on standard error. The session continues after malformed input or a command error. A pipe with any such error ends with status 2. Run `vcd` or `pbm` as the final command argument in a separate scripted invocation to keep the export stream clean.

## Following Wick source

```sh
mise run run -- debug-os --input abc examples/wick/stream.wick examples/wick/meter.wick -- 'break 2:@15' go clear mark 'into 2' 'stack 2' 'locals 2 1' 'finish 2' restore 'next 2' 'source 2'
```

This stops at the first call of `decimal`. After entering the function you can inspect its caller and step out. Replaying with `next` steps over the same call.

| Command | Effect |
| --- | --- |
| `break PID:@LINE` | Stop at the first executable instruction attributed to that source line |
| `source PID[:LINE]` | Show the current or selected line with up to two neighbors in each direction |
| `stack PID` | Show the current frame and its callers, with call sites and stack pointers |
| `locals PID [DEPTH]` | Inspect visible typed variables at depth zero or in a caller |
| `buffers PID` | List buffer names, lengths, logical addresses, data placement and declaration lines |
| `buffer PID:NAME [N]` | Show up to 16 words by default or exactly 1–32 on request |
| `into PID [N]` | Advance to another source line, entering user functions |
| `next PID [N]` | Advance to another source line in this function or a caller |
| `finish PID [N]` | Continue until execution reaches a caller or the task exits |

Before boot, `into` and `next` stop at the first body instruction for the requested PID. Source steps skip function setup, return sequences and shared runtime code. They also stop when a loop reaches the same instruction again. Each step runs up to N machine cycles, default 10000. It follows the selected PID through other tasks' dispatches and kernel execution. Any active breakpoint, trap or watch can stop the machine first.

Frame zero is the current function. Caller locations identify the instructions that called the next frame. Values show their declared types and current locations as registers, constants or hexadecimal logical stack addresses. Registers are reconstructed across saved links, including while a task is suspended. A changed instruction, an invalid return site or an inconsistent stack pointer can prevent a stack walk.

Typed symbols come from boot-time Wick tasks or verified Wick source registered for an installed application. Generated assembly has its own instruction lines. A declaration folded away by the compiler may have no executable instruction for a breakpoint. Use `list FILE` to find available lines and `break PID:FUNCTION` to stop at the entry before any setup.

Use `buffer 1:readings[2] 3` to see the three words beginning at index two. Columns show the index, hexadecimal and decimal representations and the printable ASCII character, using a dot for other values. `mem` and `watch` also accept checked indexed addresses. A request using brackets must fit in the declared buffer. A plain assembly address or expression is checked against the whole task window.

```sh
mise run run -- debug-os --signal 128:0,1023 examples/wick/scope.wick -- 'break 1:@9' go 'buffers 1' 'buffer 1:readings[2] 3'
```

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

A child [spawned from memory](kernel.md#starting-and-joining-tasks) has no source map. The trace marks its instructions `dynamic` and decodes them from live RAM. Use numeric addresses such as `break 2:4` after the child has been allocated. A collected slot disappears from `tasks`. PID-qualified breakpoints and watches belong to that process instance. Physical addresses continue to refer to the same words even after a new process occupies the slot.

## Following an installed program

```sh
mise run run -- disk new samples.img
mise run run -- disk install samples.img settle examples/wick/settle.wick
mise run run -- debug-shell --disk samples.img --symbols settle examples/wick/settle.wick 'feed run settle 732' 'break-file settle @67' 'go 40000' modules 'stack 3' 'locals 3 1' 'buffer 3:readings'
```

The [calibration program](lab.md#find-an-operating-point) has stopped inside `average`. The top frame accumulates samples. In its caller, the target is 732 and the first trial duty is 32. To watch the first computed mean appear in the trial log, repeat the session with `-i` appended. Type `clear`, then `watch write 3:curve[4]` and `go`.

Supply one `--symbols NAME FILE` option per installed application before the commands in `debug-shell` or before the boot tasks in `debug-os`. The debugger reassembles or recompiles the file and rejects any mismatch with the installed words before execution. The guest loader still reads and validates the application through the disk controller. At process publication the debugger compares the name, length and complete payload with the registered image. A program replaced with different code during the session runs without the old source mapping.

`modules` reports registered names and the PID and publication cycle of each loaded instance. `break-file NAME TARGET` accepts a label, an instruction address or a source line beginning with `@`. It can stop before the first instruction, even when the child does not exist yet. It remains active for later launches under that name. Use `clear` to remove it. Only one execution breakpoint is active at a time. An assembly map supports labels and line breakpoints. A Wick map adds typed locals, buffer views, stack inspection and source stepping.

## Following a file update

```sh
mise run run -- debug-os examples/os/boots.ff -- 'catch call 16' go 'watch write 0xff31' go drive go drive clear go uart
```

The first stop follows the guest file write request. Each of the next two stops catches the command store, once for the new data and once for the new directory. At both stops three cycles of the controller transfer remain. Use `catch call N` to select service 0–255 or `catch fault N` for one [fault code](isa.md#protected-execution) in 1–5.

The access forms of `watch` report the value actually transferred and the PC of the instruction in `from`. A relocated access shows the logical address as well. The PC after `cycle` belongs to the next event. These watches see successful loads, stores, pushes and pops. They ignore instruction fetches, internal context swaps, sector completions, stalled loads and rejected accesses. A plain value watch can also see changes made by a device.

## Capturing a waveform after a trigger

```sh
mise run run -- debug-os examples/os/boots.ff -- 'catch call 16' go 'vcd 2000' > write.vcd
mise run run -- debug examples/metronome.ff 'break beat' go 'vcd 32' > handler.vcd
```

As the last command, `vcd N` sends the preceding debugger output and final state to standard error. Standard output contains only a Value Change Dump. The capture advances from the current state for up to 4096 cycles or until the machine stops. It ignores breakpoints, watches and catch conditions during the interval. The requested interval must fit in the remaining debugger budget.

Timestamp zero records the initial state with no bus transfer. Each later timestamp marks a completed cycle relative to the trigger. `cycles` gives the absolute low 32 bits of the machine clock. A final timestamp closes the last sample. The ten [device signals](devices.md#logic-analyzer) are joined by these groups.

| Signals | Interpretation |
| --- | --- |
| `pc`, `flags`, `user`, `enabled`, `countdown` | CPU and timer state after the step |
| `sector`, `command`, `remaining`, `reads`, `writes` | Selected sector, active command, remaining cycles and completed transfers |
| `pwm_duty`, `pwm_active`, `pwm_pin`, `pwm_filter`, `external` | Requested and latched duty, output bit, filtered and external levels |
| `adc_input`, `adc_interval`, `adc_remaining`, `adc_held` | Channel, sample interval, remaining conversions and most recently sampled level |
| `adc_count`, `adc_total`, `adc_lost` | FIFO depth, completed and dropped conversions |
| `plot_pins`, `plot_x`, `plot_y`, `plot_limits` | Step, direction and pen outputs, head coordinates and travel switches |
| `plot_faults`, `plot_moves`, `plot_missed`, `plot_marks` | Sticky errors, accepted and rejected axis steps and distinct inked points |
| `event` | 0 initial, 1 ordinary retirement, 2 idle, 3 IRQ entry, 4 system call, 5 preemption, 6 user fault |
| `origin`, `context` | Mode before the step (0 supervisor, 1 user, 2 handler) and physical user descriptor address |
| `event_pc`, `instruction`, `detail`, `retired` | PC before the step, fetched word for retirements or faults, trap detail and retirement bit |
| `bus_kind`, `bus_address`, `bus_value`, `bus_logical` | Transfer type (0 none, 1 read, 2 write), physical address, word and pre-translation address |

In the first capture, look for a write of 2 to ff31. The controller's remaining count is 3 immediately after submission. At the third following edge it reaches zero and `writes` advances. The next command publishes the catalog. For bursts of equal data the bus signals may stay constant over multiple timestamps. Count one transfer per cycle while `bus_kind` is nonzero.

## Accounting for execution time

```sh
mise run run -- debug examples/metronome.ff 'profile 100'
mise run run -- debug-os --quantum 3 examples/os/duet.ff -- 'profile 6000' tasks uart
mise run run -- debug-os examples/os/boots.ff -- 'catch call 16' go mark 'profile 2000' restore 'vcd 2000' > write.vcd
```

`profile N` advances up to N cycles from the current state, ignoring breakpoints and watches during that interval. It stops early when the board stops. The requested interval must fit in the remaining debugger budget. The last example profiles a guest file write and then replays the same interval for waveform export.

The first line accounts for all cycles. Add retired instructions, idle cycles, IRQ entries, user preemptions and fault traps to recover the total. A system call retires an instruction. A pending timer preempting a user, an interrupt entry from the supervisor and a CPU waiting between instructions each count separately. A stopped supervisor or suspended input load consumes no cycles.

The next lines split retirements between the supervisor, interrupt handler and users. `covered` counts physical instruction addresses that retired at least once. RAM and I/O counts refer to explicit data transfers. For an OS session, the per-PID breakdown includes child activity even after collection. Counts for successive occupants of a reused window are combined. `file=NAME` identifies a registered image. `file=mixed` means a slot was used by different maps or both mapped and unregistered code in the interval. The `svc` row lists call number and frequency.

The five most frequent physical addresses appear first by descending count, then by ascending address. Line numbers refer to the original source map. Unmapped or mixed dynamic tasks have a logical PC in place of a line number. For the duet, the leading entries are the supervisor loop that clears the child's page. The two user programs retire 19 instructions between them.

The three-instruction quantum makes it easy to measure the cost of clearing memory. The original loop checked the address after each word. With that loop the duet took 3,262 simulated cycles and performed 587 RAM writes. Storing eight zero words per pass and then clearing the remainder brings the same run to 1,512 cycles in this release. It still makes 587 RAM writes, retires the same 19 user instructions and produces `=*`. These figures describe this program and quantum in the simulator.
