# Changelog

## 0.18.0

Firefly now builds with Blood itself.

- A page where the whole computer runs in the browser: draw on the plotter's paper, type in the shell, play Snake, change the source, stop at a line and run backwards.
- A WebAssembly library with a small JavaScript module, for pages of your own.
- `snake.ff`, a game for the light panel, and `wink.wick`, a small program to start from.
- Every command has options and `--help`, and there is `--version`. `run FILE CYCLES INPUT` is now `run FILE --cycles N --input TEXT`, the same goes for `wave`, and `os` and `hex` take `--cycles`.
- `run` and `hex` print the light panel and the plotter sheet when a program used them. The commands `panel` and `paper` are gone, inside the debugger they remain.
- `run IMAGE.hex` replaces `load`. `guest kernel`, `guest shell` and `guest tools` replace `kernel` and `app`.
- Runs stop after 100,000 cycles unless you say otherwise, `wave` after 4,096. A live shell counts them from the last key it read, so it stays open as long as you type.
- The exit status is 0 after a halt, 1 after a fault, 2 for refused input, 3 when the cycles ran out and 4 when every task waits.
- `debug` without commands reads them from standard input. The live debugger takes any number of commands, and a wrong `vcd` or `pbm` is refused before anything runs.
- When a Wick program has several mistakes, the first in the source is reported.
- A bare machine starts with a blank disk. The formatted one comes with the kernel.
- The Python checks are now tests in Blood.

## Earlier versions

- 0.17.0: pen plotter, and a program that draws files
- 0.16.0: debugger that runs backwards
- 0.15.0: signal analyzer, counted loops in Wick
- 0.14.0: line editor, files move between host and disk
- 0.13.0: installed programs can be debugged with their source
- 0.12.0: dimmer, filter, converter and two instruments
- 0.11.0: programs of up to 446 words, programs start programs, Life
- 0.10.0: Wick source lines and variables in the debugger
- 0.9.0: buffers, files and the light panel in Wick
- 0.8.0: Wick, a typed language with its compiler
- 0.7.0: profiles, and waveforms from any point of a run
- 0.6.0: programs start from the disk
- 0.5.0: disk with files that outlive a boot
- 0.4.0: shell and debugger
- 0.3.0: operating system with several tasks
- 0.2.0: serial port, timer and light panel
- 0.1.0: processor, assembler and disassembler
