import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { openFirefly } from "../web/firefly.js";

const read = (path) => readFile(new URL(`../${path}`, import.meta.url));
const text = async (path) => (await read(path)).toString();
const firefly = await openFirefly(read("build/firefly.wasm"));

const rule = firefly.load(await text("examples/rule30.ff"));
assert.equal(rule.program.rows[0].text, "li r0, 0x1010");
const start = rule.machine.snapshot();
let frame;
do frame = rule.machine.advance(5); while (frame.stop === "Cycles");
assert.deepEqual([frame.stop, frame.lights.captured, frame.lights.levels.length], ["Halted", 3, 64]);
assert.equal(start.advance(1).cycles, 1);
assert.deepEqual([...rule.machine.peek(0, 2)], [0x2000, 0x1010]);

const plot = firefly.load(await text("examples/wick/plot.wick"), { wick: true });
assert.match(plot.program.report, /install=yes slots=5$/);

const shell = firefly.shell();
shell.install("plot", await text("examples/wick/plot.wick"), { wick: true });
shell.putFile("path", await read("examples/sail.path"));
const drawn = shell.advance(1_000_000, { input: "run plot\n" });
assert.deepEqual([drawn.stop, drawn.reader, drawn.sheet.marks], ["NeedsInput", 1, 219]);
shell.endInput();
assert.equal(shell.advance(100_000).stop, "Halted");

const loop = firefly.load("loop: addi r0, 1\nbra loop");
assert.equal(loop.machine.advance(100, { breakpoints: [1] }).ran, 1);
assert.throws(() => firefly.load("nop\nli r9, 1"), { message: "expected r0..r7, found r9", line: 2 });

console.log("The WebAssembly library loads, runs, draws and refuses as it should.");
