import { openFirefly } from "./firefly.js";
import { Computer } from "./computer.js";
import { DISKS } from "./disks.js";
import { Keys } from "./keys.js";
import { Listing } from "./listing.js";
import { Lights, Memory, hex } from "./panel.js";
import { Paper } from "./paper.js";

const STEER = { ArrowUp: "w", ArrowLeft: "a", ArrowDown: "s", ArrowRight: "d" };
const CLOCKS = [1, 5, 20, 100, 500, 2_000, 5_000, 10_000, 20_000, 40_000, 100_000, 300_000, 1_000_000];
const FOLLOW_BELOW = 1_000;
const PAUSE_BEFORE_BUILD = 450;
const KERNEL_REGIONS = [["kernel", 0, 0x800], ["shell", 0x800, 0xa00], ["tools", 0xa00, 0xc00]];

const $ = (id) => document.getElementById(id);
const isCalm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const isNarrow = matchMedia("(max-width: 759px)");
const texts = new Map();
let disk = DISKS.boat;
let files = [];
let shown = 0;
let stops = new Map();
let building = 0;
let isVisible = true;
let heard = "";
let choice = 0;

const [firefly] = await Promise.all([openFirefly(fetch("firefly.wasm")), read(DISKS.boat)]).catch((problem) => {
  $("state").textContent = "The computer did not load. Reload the page to try again.";
  throw problem;
});
const computer = new Computer(firefly);
const lights = new Lights($("lights"));
const memory = new Memory($("ram"), $("word"));
const paper = new Paper($("paper"), (path) => {
  const stroke = paper.pencil.at(-1);
  ask(`put path ${path}`, "run plot");
  if (!paper.pencil.length) paper.pencil = [stroke];
});
const listing = new Listing(
  { source: $("source"), paint: $("paint"), gutter: $("gutter"), scroller: $("scroller") },
  () => {
    clearTimeout(building);
    building = setTimeout(rebuild, PAUSE_BEFORE_BUILD);
  },
  toggleStop,
);
const keys = new Keys($("keys"), press);
const registers = Array.from({ length: 8 }, (_, index) => {
  const [name, value] = [document.createElement("dt"), document.createElement("dd")];
  name.textContent = `r${index}`;
  const pair = document.createElement("div");
  pair.append(name, value);
  $("registers").append(pair);
  return value;
});

async function read({ files: wanted }) {
  await Promise.all(wanted.map(async ({ source }) => {
    if (texts.has(source)) return;
    const answer = await fetch(source);
    if (!answer.ok) throw new Error(`${source} did not load`);
    texts.set(source, await answer.text());
  }));
}

async function insert(name) {
  const turn = choice += 1;
  try {
    await read(DISKS[name]);
  } catch {
    if (turn === choice) {
      $("built").textContent = "This disk did not load. Check your connection and choose it again.";
      $("built").classList.add("wrong");
    }
    return false;
  }
  if (turn !== choice) return false;
  disk = DISKS[name];
  files = disk.files.map((file) => ({ ...file, text: texts.get(file.source) }));
  shown = 0;
  stops = new Map();
  computer.breakpoints = new Set();
  for (const button of document.querySelectorAll("[data-disk]")) {
    if (button.matches("button")) button.setAttribute("aria-pressed", button.dataset.disk === name);
    else button.hidden = button.dataset.disk !== name;
  }
  $("sheet").classList.toggle("open", name === "boat");
  paper.isOpen = name === "boat";
  keys.light(disk.files[0].bare ? ["w", "a", "s", "d", ...Object.values(STEER), ...Object.keys(STEER)] : []);
  boot(disk.script);
  open(0);
  $("computer").classList.toggle("bare", computer.isBare);
  return true;
}

function ask(...lines) {
  if (computer.isOver) boot([]);
  computer.say(...lines);
}

function boot(script) {
  computer.isRunning = true;
  computer.insert(files, script);
  paper.forget();
  memory.replace(computer.machine.peek(0, 4096));
  label();
  report();
  if (isCalm) computer.finish(200_000);
  show();
}

function rebuild() {
  texts.set(files[shown].source, files[shown].text = $("source").value);
  try {
    boot(disk.script);
  } catch (problem) {
    const file = problem.file && problem.file !== files[shown].name ? `${problem.file}, ` : "";
    $("built").textContent = problem.line ? `${file}line ${problem.line}: ${problem.message}` : file + problem.message;
    $("built").classList.add("wrong");
    listing.mark(new Set(stops.keys()), file ? null : problem.line);
    return;
  }
  for (const line of stops.keys()) stops.set(line, addressOf(line));
  computer.breakpoints = new Set([...stops.values()].filter((address) => address !== undefined));
  listing.mark(new Set(stops.keys()), null);
}

function report() {
  const { words, report: details } = computer.program;
  const slots = details?.match(/slots=(\d)/)?.[1] ?? Math.ceil((words + 2) / 64);
  $("built").classList.remove("wrong");
  $("built").textContent = computer.isBare
    ? `${words} words of machine code, no operating system`
    : `${words} words of machine code, ${slots} of 7 places on the disk`;
}

function open(index) {
  shown = index;
  $("tabs").replaceChildren(...files.map((file, at) => {
    const tab = document.createElement("button");
    tab.type = "button";
    tab.textContent = file.name;
    tab.setAttribute("aria-pressed", at === index);
    tab.addEventListener("click", () => open(at));
    return tab;
  }));
  listing.open(files[index]);
  listing.mark(index === 0 ? new Set(stops.keys()) : new Set(), null);
  $("stop").hidden = index !== 0;
  nameStop();
}

function addressOf(line) {
  const row = computer.program.rows.find((each) => each.line === line);
  return row && row.address + computer.base;
}

function lineWithCode(from) {
  const code = computer.program.rows.filter((row) => row.line >= from && !row.text.startsWith(".word"));
  const lines = code.map((row) => row.line);
  return lines.length ? Math.min(...lines) : null;
}

function toggleStop(from) {
  const line = lineWithCode(from);
  if (shown !== 0 || !line) return;
  if (stops.has(line)) stops.delete(line);
  else stops.set(line, addressOf(line));
  computer.breakpoints = new Set(stops.values());
  listing.mark(new Set(stops.keys()), null);
  nameStop();
}

function nameStop() {
  const line = lineWithCode(listing.caretLine);
  $("stop").disabled = !line;
  $("stop").textContent = stops.has(line) ? `Don’t stop at line ${line}` : `Stop at line ${line ?? listing.caretLine}`;
}

function label() {
  const { words } = computer.program;
  const own = computer.isBare ? [[disk.program, 0, Math.max(words, 512)]] : [...KERNEL_REGIONS, [disk.program, 0xc00, 0xe00]];
  $("regions").replaceChildren(...own.map(([name, from, to]) => {
    const item = document.createElement("li");
    item.textContent = name;
    item.dataset.from = from;
    item.dataset.to = to;
    item.style.setProperty("--from", from / 4096);
    item.style.setProperty("--size", (to - from) / 4096);
    return item;
  }));
}

function hush() {
  computer.script = [];
  computer.line = "";
  computer.typed = 0;
}

function press(key) {
  keys.flash(key);
  if (computer.script.length) hush();
  if (computer.isBare) {
    const sent = STEER[key] ?? { Enter: "\n", Backspace: "\b" }[key] ?? (key.length === 1 ? key.toLowerCase() : "");
    computer.type(sent);
  } else if (key === "Enter") {
    computer.enter();
  } else if (key === "Backspace") {
    computer.erase();
  } else if (key.length === 1) {
    computer.type(key);
  }
  $("typed").value = computer.line;
  show();
}

function isDone() {
  return computer.isOver || (computer.isRunning && computer.isWaiting && !computer.script.length);
}

function state() {
  const { frame } = computer;
  if (computer.isRewinding) return computer.moments.length ? "Running backwards" : "That is where it began";
  if (frame.stop === "Crashed") return `Crashed: ${frame.report.split(" pc=")[0]}`;
  if (frame.stop === "Halted") return "Halted. Press Again";
  if (computer.stoppedAt) return `Stopped at line ${computer.stoppedAt}`;
  if (!computer.isRunning) return "Paused";
  if (computer.isWaiting) return computer.script.length ? "Typing" : "Waiting for you to type";
  return "Running";
}

function show() {
  const { frame, row, at } = computer;
  lights.show(frame.lights.levels);
  paper.show(frame.sheet);
  $("sheet").style.setProperty("--x", frame.sheet.x);
  $("sheet").style.setProperty("--y", frame.sheet.y);
  $("sheet").classList.toggle("down", frame.sheet.is_pen_down);
  memory.show(computer.machine.peek(0, 4096));
  frame.registers.forEach((value, index) => {
    registers[index].textContent = hex(value);
  });
  $("pc").textContent = hex(at);
  $("cycle").textContent = frame.cycles.toLocaleString("en-US");
  const region = [...$("regions").children].find(({ dataset }) => at >= dataset.from && at < dataset.to);
  for (const item of $("regions").children) item.classList.toggle("busy", item === region);
  $("next").textContent = row?.text ?? `in the ${region?.textContent ?? "dark"}`;
  if (shown === 0) {
    const lines = computer.visited.map((address) => computer.lines.get(address)?.line).filter(Boolean);
    if (!computer.isRunning && row?.line) lines.push(row.line);
    listing.glow(lines, !computer.isRunning || computer.speed < FOLLOW_BELOW);
  }
  speak();
}

function speak() {
  $("state").textContent = state();
  $("run").textContent = isDone() ? "Again" : computer.isRunning ? "Pause" : "Run";
  const typed = `${computer.prompt}${computer.line}`;
  $("text").firstChild.data = computer.screen + typed;
  $("screen").scrollTop = $("screen").scrollHeight;
  if (document.activeElement !== $("typed")) $("typed").value = computer.line;
  if (computer.isWaiting && !computer.script.length && computer.screen !== heard) {
    heard = computer.screen;
    $("heard").textContent = heard.split("\n").slice(-6).join("\n");
    lights.describe();
  }
}

function setSpeed() {
  computer.speed = CLOCKS[$("speed").value];
  const text = computer.speed === 1 ? "1 cycle a second" : `${computer.speed.toLocaleString("en-US")} cycles a second`;
  $("clock").textContent = text;
  $("speed").setAttribute("aria-valuetext", text);
}

function rewind(isRewinding) {
  if (computer.isRewinding === isRewinding) return;
  computer.isRewinding = isRewinding;
  computer.isRunning = false;
  computer.stoppedAt = null;
  $("rewind").classList.toggle("pressed", isRewinding);
  show();
}

let last = performance.now();
function loop(now) {
  const seconds = Math.min(0.1, (now - last) / 1000);
  last = now;
  if (isVisible) {
    const isWaiting = computer.isWaiting;
    if (computer.tick(seconds)) {
      show();
    } else {
      memory.cool();
      if (shown === 0 && computer.isRunning) listing.glow([], false);
    }
    if (computer.isWaiting && !isWaiting && !computer.script.length) paper.forget();
  }
  requestAnimationFrame(loop);
}

for (const button of document.querySelectorAll("button[data-disk]")) {
  button.addEventListener("click", async (event) => {
    if (!await insert(button.dataset.disk)) return;
    if (event.detail) $("typed").focus({ preventScroll: true });
    if (isNarrow.matches && button.dataset.disk !== "boat") {
      $("machine").scrollIntoView({ behavior: isCalm ? "auto" : "smooth", block: "nearest" });
    }
  });
}
for (const button of document.querySelectorAll("[data-type]")) {
  button.addEventListener("click", async () => {
    if (disk !== DISKS[button.dataset.on] && !await insert(button.dataset.on)) return;
    hush();
    ask(...button.dataset.type.split("|"));
    $("computer").scrollIntoView({ behavior: isCalm ? "auto" : "smooth", block: "start" });
  });
}
$("run").addEventListener("click", () => {
  if (isDone()) boot(disk.script);
  else computer.isRunning = !computer.isRunning;
  computer.stoppedAt = null;
  show();
});
$("step").addEventListener("click", () => {
  computer.step();
  show();
});
$("back").addEventListener("click", () => {
  computer.back();
  show();
});
$("rewind").addEventListener("pointerdown", (event) => {
  if (!event.button) rewind(true);
});
for (const name of ["pointerup", "pointerleave", "pointercancel", "blur", "keyup"]) {
  $("rewind").addEventListener(name, () => rewind(false));
}
$("rewind").addEventListener("keydown", (event) => {
  if (event.key !== " " && event.key !== "Enter") return;
  event.preventDefault();
  rewind(true);
});
$("rewind").addEventListener("contextmenu", (event) => event.preventDefault());
$("fresh").addEventListener("click", () => boot([]));
$("stop").addEventListener("click", () => toggleStop(listing.caretLine));
for (const name of ["keyup", "click", "focus"]) $("source").addEventListener(name, nameStop);
$("speed").addEventListener("input", setSpeed);
$("typed").addEventListener("input", () => {
  if (computer.isBare) return;
  if (computer.script.length) hush();
  computer.line = $("typed").value;
  show();
});
$("typed").addEventListener("keydown", (event) => {
  if (event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
  if (computer.isBare) {
    if (!STEER[event.key] && event.key.length !== 1 && event.key !== "Enter") return;
    event.preventDefault();
    press(event.key);
  } else if (event.key === "Enter") {
    event.preventDefault();
    press("Enter");
  } else {
    keys.flash(event.key);
  }
});
document.addEventListener("keydown", (event) => {
  if (!isVisible || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.target.closest("input, textarea, a, main > :not(.desk)")) return;
  if (computer.isBare && STEER[event.key]) {
    event.preventDefault();
    press(event.key);
  } else if (/^[a-z0-9+-]$/i.test(event.key)) {
    $("typed").focus({ preventScroll: true });
  }
});
new IntersectionObserver(([entry]) => {
  isVisible = entry.isIntersecting;
}).observe($("computer"));

setSpeed();
await insert("boat");
document.documentElement.classList.add("ready");
requestAnimationFrame(loop);
