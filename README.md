# Firefly

Firefly is a headless, word-addressed 16-bit computer implemented in Blood. Its eight registers, 4,096 words of RAM and deterministic clock fit in a single machine value. You can step it one instruction at a time or run a fixed budget.

## Try it

Install [mise](https://mise.jdx.dev/). It builds the pinned [Transfusion](https://github.com/AfkaraLP/transfusion) interpreter once.

```sh
mise install
mise run test
mise run run -- hex 10 2000 0003 31ff 82fe 0000
```

This loads 3 into r0, subtracts 1, branches back while the result is nonzero and halts after eight cycles. The final PC is 0005 and the zero and carry flags are set. Try a budget of 3 to stop at the second iteration.

Supply one to four hexadecimal digits per word and a decimal budget from 1 to 100000. The process exits with 0 on halt, 1 on a machine fault, 2 on invalid input and 3 when the budget expires. See the [instruction set](docs/isa.md) to encode other programs.

## Compile a guest program

```sh
mise run run -- check examples/wick/slots.wick
mise run run -- compile examples/wick/slots.wick
mise run run -- os 20000 --input 'one two three' examples/wick/stream.wick examples/wick/meter.wick
```

[Wick](docs/wick.md) is a statically typed language for Firefly tasks. Its compiler emits ordinary assembly, computes stack requirements and keeps source locations for the debugger. The two example tasks use a mailbox to count newlines, words and bytes. Expect `0 3 13`.

## Use the shell

```sh
mise run run -- shell 'echo hello' 'sum 20 21 1' ps time led
mise run run -- shell
```

The [shell](docs/shell.md) and its diagnostics service are two isolated guest programs. Use one quoted argument per command, pipe in a script, or run without arguments for a live prompt.

## Keep data between boots

```sh
mise run run -- disk new field.img
mise run run -- shell --disk field.img 'put note first light' ls
mise run run -- shell --ro field.img 'cat note'
mise run run -- os 10000 --disk field.img examples/os/boots.ff
mise run run -- disk check field.img
```

The [disk guide](docs/storage.md) explains the 2 KiB volume, recovery and writeback rules. The guest kernel shares seven 64-word slots across files. A file can use up to 448 words. Run the [boot counter](examples/os/boots.ff) twice to see its value increase. Without a disk path each boot has fresh media.

## Edit a host file on the guest

```sh
mise run run -- disk new desk.img
mise run run -- disk install desk.img edit examples/wick/edit.wick
mise run run -- disk import desk.img note examples/note.txt
mise run run -- shell --disk desk.img 'run edit' note t n - '+Bring spare cells.' p x
mise run run -- disk export desk.img note revised.txt
```

This replaces the second line of [the note](examples/note.txt) and prints both lines. The [editor](docs/editor.md) is a Wick program running in its own 512-word page. You can also [transfer 16-bit samples](docs/storage.md#moving-files) from the measurement lab.

## Install an application

```sh
mise run run -- disk new panel.img
mise run run -- disk install panel.img bars examples/os/bars.ff
mise run run -- shell --disk panel.img 'put levels 21438567' 'run bars'
```

The kernel loads up to 446 words directly into a free protected window. The shell can supply an initial word with `run NAME 42`. The [display examples](docs/programs.md) include a scrolling cellular automaton whose history survives reboot. Use `disk dis panel.img bars` to inspect the installed words as assembly. Two [Wick display tasks](docs/programs.md#wick-display-tasks) save a scrolling history and evolve a glider on an eight-by-eight torus.

## Measure a signal

```sh
mise run run -- os 18000 --signal 128:0,1023 examples/wick/scope.wick
mise run run -- os 24000 --signal 128:0,1023 examples/wick/bands.wick
mise run run -- run examples/charge.ff 1800
```

The [measurement bench](docs/lab.md) combines a simulated PWM pin, a low-pass circuit, a timed converter and guest software. Install the scope and the calibration tool together to measure a repeating input and save the trial readings from a feedback loop. The [Walsh analyzer](docs/lab.md#measure-changes-of-direction) displays eight signed signal components by magnitude and lets you replay a recording.

## Plot a drawing

```sh
mise run run -- paper examples/spiral.ff 5000
mise run run -- disk new studio.img
mise run run -- disk install studio.img plot examples/wick/plot.wick
mise run run -- disk import studio.img path examples/sail.path
mise run run -- shell --ro studio.img 'run plot'
mise run run -- debug-shell --ro studio.img 'feed run plot' 'go 100000' pbm > sail.pbm
```

Draw a spiral by driving the motor pins from assembly. Then use the [vector program](docs/plotter.md) to draw a sailboat on the simulated 32 by 32 sheet. A Wick task converts the file into steps, and the guest supervisor times the pulses. Export the result as a portable bitmap or inspect individual pulses in the debugger.

## Boot the operating system

```sh
mise run run -- os 5000 --input Firefly examples/os/source.ff examples/os/hex.ff
mise run run -- pack examples/os/alarm.ff examples/os/wait.ff > boot.hex
mise run run -- load boot.hex 1800
```

The first command launches two protected tasks. The reader sends bytes through a bounded mailbox and the formatter prints `46697265666C79`. The second pair of commands exports a memory image and boots it from address zero. A sleeping sender wakes the receiver before its deadline.

The [guest kernel](docs/kernel.md) schedules up to four programs on the simulated CPU. It handles system calls, child processes, faults, timeouts and deadlock. Print its assembly with `mise run run -- kernel`.

## Assemble and run

```sh
mise run run -- asm examples/divmod.ff
mise run run -- run examples/divmod.ff
mise run run -- run examples/sort.ff 500
```

The assembler prints words suitable for `hex`. The `run` command loads them directly, with a default budget of 10000 cycles. The [division routine](examples/divmod.ff) divides 56789 by 123, leaving the quotient 01cd in r2 and the remainder 0056 in r3. The [insertion sort](examples/sort.ff) orders signed words in RAM and returns the minimum and maximum in r0 and r1.

## Inspect a program

```sh
mise run run -- list examples/sort.ff
mise run run -- dis 2000 0003 31ff 82fe 0000
```

A listing prints the address, encoded words, decoded operands and original line number in brackets. It skips unoccupied addresses and marks explicit data. Raw disassembly has no source map, so it decodes linearly, preserving illegal words and incomplete instructions as `.word`. Its output can be assembled again.

## Pause and replay

```sh
mise run run -- debug examples/sort.ff 'break shift' go 'watch data+1' go regs 'mem data 8'
mise run run -- debug examples/sort.ff record 'go 120' 'last write data' 'mem data 2' step 'mem data 2'
mise run run -- debug-shell 'line sum 2 3' 'break 1:sum' go tasks clear go uart
mise run run -- debug-os --quantum 3 examples/os/duet.ff -- 'profile 6000' tasks uart
mise run run -- debug-os examples/os/boots.ff -- 'catch call 16' go 'vcd 2000' > write.vcd
```

The [debugger](docs/debug.md) can trace machine cycles, catch traps, inspect saved registers and replay a checkpoint including peripheral state. Start [recording](docs/debug.md#reverse-execution) to find the last instruction that wrote to an address or step backwards across a function call. Append `-i` for a terminal session. With Wick tasks you can also [step by source line](docs/debug.md#following-wick-source), inspect typed locals and read caller frames. Supply [matching source files](docs/debug.md#following-an-installed-program) to inspect an application launched from disk. Profile an interval to find the busiest instructions or export a waveform starting at a selected system call.

## Drive the board

```sh
mise run run -- run examples/upper.ff 250 'Hello, world!'
mise run run -- panel examples/lantern.ff 250
mise run run -- panel examples/embers.ff 400
mise run run -- wave examples/rule30.ff 500 > rule30.vcd
```

The [device guide](docs/devices.md) covers the serial port, interrupt controller, periodic timer, disk controller, multiplexed LED matrix, analog inputs and plotter. The guest drives individual row and column signals. Firefly integrates their on-time to display a frame and can export transitions for a logic analyzer.

## Verification

`mise run test` checks the package and runs the native Blood tests. With Python 3 installed, `mise run oracle` compares ALU results, flags, division and branch conditions against independent arithmetic, round-trips example images and checks exit statuses. It also reconstructs display frames, serial traffic and interrupt timing from VCD transitions, models scheduling, exercises the shell and debugger and checks complete disk images byte for byte. The application suite follows a nested child through its lifetime and checks saved and displayed cellular automaton rows.

The Wick suite compares both constant-folded expressions and runtime computations with host integers, then runs the same code from source, system images and guest files.

Read the release notes for [v0.17.0](docs/releases/v0.17.0.md), [v0.16.0](docs/releases/v0.16.0.md), [v0.15.0](docs/releases/v0.15.0.md), [v0.14.0](docs/releases/v0.14.0.md), [v0.13.0](docs/releases/v0.13.0.md), [v0.12.0](docs/releases/v0.12.0.md), [v0.11.0](docs/releases/v0.11.0.md), [v0.10.0](docs/releases/v0.10.0.md), [v0.9.0](docs/releases/v0.9.0.md), [v0.8.0](docs/releases/v0.8.0.md), [v0.7.0](docs/releases/v0.7.0.md), [v0.6.0](docs/releases/v0.6.0.md), [v0.5.0](docs/releases/v0.5.0.md), [v0.4.0](docs/releases/v0.4.0.md), [v0.3.0](docs/releases/v0.3.0.md), [v0.2.0](docs/releases/v0.2.0.md) and [v0.1.0](docs/releases/v0.1.0.md).
