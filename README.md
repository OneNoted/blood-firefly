# Firefly

A 16-bit computer that exists only as software: a simulator with its own assembler, a small language, an operating system with a shell, a pen plotter and a debugger that runs backwards. Use it in your browser or in a terminal.

**[Try it in the browser](https://onenoted.github.io/blood-firefly/)** | [Guides](#guides) | [Releases](https://github.com/OneNoted/blood-firefly/releases/latest) | [![CI](https://github.com/OneNoted/blood-firefly/actions/workflows/ci.yml/badge.svg)](https://github.com/OneNoted/blood-firefly/actions/workflows/ci.yml)

[![The Firefly computer: a plotter has drawn a sailboat on a sheet of paper, below it a screen, a panel of lights, a map of all memory and a keyboard, beside it the source of the drawing program](site/computer.webp)](https://onenoted.github.io/blood-firefly/)

On the page you draw on the paper with your pointer, and a program on the simulated processor steps two motors until the pen has copied you. Hold Rewind and the ink goes back into the pen. Snake, the Game of Life, a line editor and an empty program to start from are one click away, all with their source.

## What you can do

- **Write assembly for a machine you can keep in your head.** 8 registers, 4,096 words of memory, one cycle per instruction. `firefly run examples/snake.ff` starts a program, `firefly list` shows its words. See [instructions and assembler](docs/isa.md).
- **Write Wick**, a small typed language that knows how much stack a program needs before it runs. `firefly check examples/wick/plot.wick` prints the numbers. See [Wick](docs/wick.md).
- **Use an operating system that is itself a guest.** `firefly shell` opens a prompt. Kernel, shell and tools are Firefly assembly and share the processor with up to two programs of yours. See [the shell](docs/shell.md) and [the kernel](docs/kernel.md).
- **Keep files on a disk** of 2 KB that survives a power cut in the middle of a write. `firefly disk new my.img` makes one. See [disks](docs/storage.md).
- **Drive devices**: [lights, timer and serial port](docs/devices.md), a [plotter](docs/plotter.md), and a [bench](docs/lab.md) with a dimmer, a filter and a converter.
- **Debug backwards.** `last write ADDRESS` goes back to the store that changed a word. See [the debugger](docs/debug.md).

## Install

The browser version needs nothing. For the terminal, take a program from the [latest release](https://github.com/OneNoted/blood-firefly/releases/latest): `firefly-linux-x86_64.tar.gz`, `firefly-linux-arm64.tar.gz` or `firefly-macos-arm64.tar.gz`. The Linux programs need glibc, nothing more.

Or build it. You need Clang and [Blood](https://blood-lang.org):

```sh
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh && sh install.sh
export PATH="$HOME/.blood/bin:$PATH"
git clone https://github.com/OneNoted/blood-firefly
cd blood-firefly
blood pkg update
mkdir -p build && blood build -o build/firefly
export PATH="$PWD/build:$PATH"
```

## A first session

Give the shell a few commands. Without any it opens a prompt.

```console
$ firefly shell 'echo hello' 'sum 20 22' ps
hello
42
pid state turns ins
1 recv 46 1056
2 ready 24 415
```

Start two programs that pass words to each other. The second one counts lines, words and bytes, and after its answer comes a line about each program.

```console
$ firefly os --input 'one two three' examples/wick/stream.wick examples/wick/meter.wick
0 3 13
pid=1 exited pc=002e result=000d instructions=255 dispatches=29 preemptions=0 queued=0
pid=2 exited pc=004e result=000d instructions=526 dispatches=26 preemptions=4 queued=0
halt cycles=3333 pc=0046 flags=0005 r0=0000 r1=000d r2=0620 r3=0001 r4=0000 r5=0620 r6=0800 r7=010d
```

Now sort a list, ask who last wrote its first word, and look at the list just before and just after that.

```console
$ firefly debug examples/sort.ff record 'go 120' 'last write data' 'mem data 2' step 'mem data 2'
recording first=0 now=0 segments=1 spent=0
limit cycle=120 pc=0012 line=19 ld r4, r3, -1
last write 0040 = ff91 from=0018 cycle=19 pc=0018 line=26 st r2, r3, 0
0040  000a 000a
step cycle=20 pc=0019 line=27 bra 0x000b
0040  ff91 000a
```

At last, let the plotter draw the boat from the picture above. The sheet is printed as text.

```sh
firefly disk new studio.img
firefly disk install studio.img plot examples/wick/plot.wick
firefly disk import studio.img path examples/sail.path
firefly shell --ro studio.img 'run plot'
```

## Guides

[Instructions and assembler](docs/isa.md), [Wick](docs/wick.md), [devices](docs/devices.md), [the shell](docs/shell.md), [the kernel](docs/kernel.md), [disks](docs/storage.md), [example programs](docs/programs.md), [the line editor](docs/editor.md), [the plotter](docs/plotter.md), [the measurement bench](docs/lab.md), [the debugger](docs/debug.md), [Firefly in a web page](docs/web.md), [changes](CHANGELOG.md)

## How it works

Firefly is written in [Blood](https://blood-lang.org). The machine is one value, and `step` turns it into the next one and says what it touched. That is why the debugger can go back: it keeps earlier machines. Instructions are one enum that the assembler, the processor and the disassembler share. A test decodes and encodes all 65,536 words. A Blood function that touches files or the clock has to say so with `needs`, the compiler checks it, and no function in `core` does, so the terminal and the web page run the same code.

| Folder | Contents |
| --- | --- |
| [core/isa](core/isa), [core/asm](core/asm) | Instructions, assembler, listings |
| [core/board](core/board) | Processor, bus and devices |
| [core/volume](core/volume), [core/os](core/os) | Disk format, kernel, shell and tools for the guest |
| [core/wick](core/wick), [core/debug](core/debug) | Compiler and debugger |
| [cli](cli), [web](web), [site](site) | Command line, WebAssembly library, page |

`mise run test` runs the tests. Many of them compare the machine with a simpler model on random programs, files and drawings.

## Limits

- The machine is invented, so its programs run nowhere else.
- A program under the kernel has 512 words for code, data and stack, and at most four programs run at once.
- The plotter knows steps and end stops, but no weight, slack or acceleration.
- A run on the command line ends after 100,000 cycles at the latest. A live shell counts them from the last key it read.
- Tested on Linux with x86-64. Blood is pre-alpha, and so is this.

## Close relatives

[Kestrel](https://github.com/OneNoted/blood-kestrel) does this for RISC-V, a processor you can buy. [Strata](https://github.com/OneNoted/blood-strata) is a log for flash memory that keeps its readings through power cuts. [Spruce](https://github.com/OneNoted/blood-spruce) is a scripting language you can also debug backwards. They belong to a [collection of programs in Blood](https://github.com/OneNoted/blood-transfusions-boogaloo).
