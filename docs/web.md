# Firefly in a web page

`mise run site` builds [the page](https://onenoted.github.io/blood-firefly/) into `build/site`. Any static server can show it. `mise run library` builds only the WebAssembly library, `build/firefly.wasm`, which imports nothing. [web/firefly.js](../web/firefly.js) is a small module that calls it.

```js
import { openFirefly } from "./firefly.js";

const firefly = await openFirefly(fetch("firefly.wasm"));
const { program, machine } = firefly.load("li r0, 6\nmuli r0, 7\nhalt");
const frame = machine.advance(100);
console.log(program.words, frame.stop, frame.registers[0]);
```

It prints `5 Halted 42`.

A machine is a `Uint8Array` of 5 to 10 KB that goes into every call and comes back changed. The library keeps nothing between calls and refuses bytes that are no machine or a damaged one. To go back in time, keep an earlier `machine.snapshot()`.

## Start a machine

| Call | Result |
| --- | --- |
| `firefly.load(source, { wick, kernel })` | `program` and `machine`. Wick programs start under the kernel, assembly on the bare machine unless `kernel` is true |
| `firefly.shell()` | A machine with kernel, shell and an empty disk |

`program.rows` lists every instruction with `address`, `size`, `words`, `text`, `label` and source `line`. Wick programs also have `assembly` and `report`, the line that `firefly check` prints.

## Use it

| Call | Effect |
| --- | --- |
| `machine.advance(cycles, { input, breakpoints })` | Hand over input, run up to 1,000,000 cycles and return a frame |
| `machine.install(name, source, { wick })` | Put a program on the disk and return its `program` |
| `machine.putFile(name, content)` | Put text or bytes on the disk, one byte per word |
| `machine.signal("128:0,1023")` | Set the external input of the [converter](lab.md#choose-a-waveform) |
| `machine.endInput()` | Say that no more input will come |
| `machine.peek(address, count)` | Read words without side effects |

Fill the disk before the first `advance`. The kernel reads the catalog once and remembers it.

Input stays attached, as at a terminal. A program that reads an empty port stops with `NeedsInput` and goes on when you pass `input`. Breakpoints are physical addresses. A program that the shell started first lives at `0xc00`.

## What a frame says

| Field | Contents |
| --- | --- |
| `stop` | `Cycles`, `Breakpoint`, `NeedsInput`, `Halted` or `Crashed` |
| `cycles`, `ran`, `retired` | Cycles since boot, cycles of this call, instructions since boot |
| `pc`, `registers`, `flags`, `mode`, `task` | The processor. `mode` is `Supervisor`, `Handler` or `User`, and `pc` counts from the start of the task's window in user mode |
| `output` | Text sent during this call |
| `lights.levels` | 64 brightness levels from 0 to 8, row by row |
| `sheet` | The plotter: 32 `rows` with the leftmost column in the highest bit, `x`, `y`, `is_pen_down`, `marks` |
| `touch` | The last load or store: `address`, `value`, `is_write` |
| `tasks`, `reader` | Programs under the kernel, and which of them waits for input |

A program that does not assemble or compile throws an `Error` with a `message` and, where one is to blame, a `line`.

## The page

[site/computer.js](../site/computer.js) keeps the clock, the typed lines and the last 3,600 machines for Rewind. It does not touch the page, so `mise run test:library` can test it without a browser. The other files in [site](../site) draw the paper, the lights and the memory. The page is plain HTML, CSS and JavaScript, loads nothing from other hosts and sends nothing.
