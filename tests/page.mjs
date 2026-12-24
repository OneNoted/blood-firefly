import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { openFirefly } from "../web/firefly.js";
import { Computer } from "../site/computer.js";
import { DISKS } from "../site/disks.js";
import { pathOf, shorten } from "../site/paper.js";

const FOLDERS = { "path": "", "ff": "", "txt": "", "wick": "wick/" };
const read = (path) => readFile(new URL(`../${path}`, import.meta.url));
const example = (source) => {
  const name = source.split("/").at(-1);
  return read(`examples/${FOLDERS[name.split(".").at(-1)]}${name}`);
};
const firefly = await openFirefly(read("build/firefly.wasm"));

async function boot(name) {
  const { files, script } = DISKS[name];
  const computer = new Computer(firefly);
  const texts = files.map(async (file) => ({ ...file, text: (await example(file.source)).toString() }));
  computer.insert(await Promise.all(texts), script);
  return computer;
}

function play(computer, seconds) {
  for (let frame = 0; frame < seconds * 60; frame += 1) computer.tick(1 / 60);
}

const boat = await boot("boat");
play(boat, 8);
assert.deepEqual([boat.isWaiting, boat.frame.sheet.marks, boat.script.length], [true, 219, 0]);
assert.equal(boat.screen, "firefly> led\nfirefly> run plot\n");
boat.say("put path M22L55", "run plot");
play(boat, 3);
assert.equal(boat.frame.sheet.marks, 223);
const { cycles, sheet } = boat.frame;
for (let count = 0; count < 50; count += 1) assert.ok(boat.back());
assert.equal(boat.frame.cycles, cycles - 50);
for (let count = 0; count < 50; count += 1) boat.step();
assert.deepEqual([boat.frame.cycles, boat.frame.sheet, boat.screen.endsWith("run plot\n")], [cycles, sheet, true]);
boat.isRewinding = true;
play(boat, 20);
assert.deepEqual([boat.frame.sheet.marks, boat.screen, boat.moments.length], [0, "", 0]);

const snake = await boot("snake");
snake.type("s");
play(snake, 1);
assert.deepEqual([snake.row !== undefined, snake.prompt], [true, ""]);
const move = snake.program.rows.find((row) => row.label === "move");
snake.breakpoints = new Set([move.address]);
play(snake, 1);
assert.deepEqual([snake.isRunning, snake.stoppedAt, snake.at], [false, move.line, move.address]);

for (const name of ["glider", "notes", "own"]) {
  const computer = await boot(name);
  play(computer, 3);
  assert.notEqual(computer.frame.stop, "Crashed", name);
}

const zigzag = Array.from({ length: 200 }, (_, at) => [at % 32, (at * 7) % 32]);
assert.ok(shorten(zigzag).length <= 18);
assert.equal(pathOf(shorten([[1, 2], [2, 3], [3, 4], [31, 4]])), "M12L34LV4");
assert.equal(pathOf([[7, 7]]), "M77L77");

console.log("The page boots every disk, draws, stops at a line and goes back cycle by cycle.");
