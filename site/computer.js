import { PROGRAM_WINDOW } from "./disks.js";

const MOMENTS = 3600;
const SLICES = 5;
const SCREEN = 1600;
const LONGEST_LINE = 63;
const TYPED_PER_SECOND = 32;

export class Computer {
  constructor(firefly) {
    this.firefly = firefly;
    this.speed = 20_000;
    this.isRunning = true;
    this.isRewinding = false;
    this.breakpoints = new Set();
  }

  insert(files, script) {
    const boot = files.find((file) => file.bare);
    let program;
    let machine;
    if (boot) {
      ({ program, machine } = this.firefly.load(boot.text, { wick: false, kernel: false }));
    } else {
      machine = this.firefly.shell();
      for (const file of files) {
        if (file.install) program = this.#blame(file, () => machine.install(file.install, file.text, { wick: true }));
        else this.#blame(file, () => machine.putFile(file.put, file.text));
      }
    }
    this.machine = machine;
    this.program = program;
    this.isBare = Boolean(boot);
    this.base = boot ? 0 : PROGRAM_WINDOW;
    this.lines = new Map(program.rows.map((row) => [row.address + this.base, row]));
    this.moments = [];
    this.script = [...script];
    this.typed = 0;
    this.line = "";
    this.pending = "";
    this.screen = "";
    this.budget = 0;
    this.visited = [];
    this.stoppedAt = null;
    this.frame = machine.advance(this.isBare ? 0 : 64);
  }

  #blame(file, action) {
    try {
      return action();
    } catch (problem) {
      problem.file = file.name;
      throw problem;
    }
  }

  get at() {
    const { mode, task, pc } = this.frame;
    return mode === "User" ? 0x800 + (task - 1) * 0x200 + pc : pc;
  }

  get row() {
    return this.lines.get(this.at);
  }

  get isWaiting() {
    return this.frame.stop === "NeedsInput" && !this.pending;
  }

  get isOver() {
    return this.frame.stop === "Halted" || this.frame.stop === "Crashed";
  }

  get prompt() {
    if (this.isBare || !this.isWaiting) return "";
    return this.frame.reader === 1 ? "firefly> " : `pid ${this.frame.reader}> `;
  }

  type(text) {
    if (this.isBare) this.pending += text;
    else this.line = (this.line + text).slice(0, LONGEST_LINE);
  }

  erase() {
    this.line = this.line.slice(0, -1);
  }

  enter() {
    if (this.isBare) return;
    this.screen += `${this.prompt || (this.screen && !this.screen.endsWith("\n") ? "\n" : "")}${this.line}\n`;
    this.pending += `${this.line}\n`;
    this.line = "";
    this.isRunning = true;
    this.stoppedAt = null;
  }

  say(...lines) {
    if (!this.script.length) this.line = "";
    this.script.push(...lines);
    this.isRunning = true;
    this.stoppedAt = null;
  }

  tick(seconds) {
    this.visited = [];
    if (this.isRewinding) return this.#rewind();
    if (!this.isRunning) return false;
    const hasTyped = this.#typeScript(seconds);
    if (this.isWaiting || this.isOver) return hasTyped;
    this.budget = Math.min(this.budget + seconds * this.speed, this.speed / 8 + 1);
    const cycles = Math.floor(this.budget);
    if (!cycles) return hasTyped;
    this.budget -= cycles;
    this.#advance(cycles, Math.min(SLICES, cycles));
    return true;
  }

  finish(cycles) {
    let left = cycles;
    while (left > 0) {
      if (this.script.length && this.isWaiting) {
        this.line = this.script.shift();
        this.enter();
      } else if (this.isWaiting || this.isOver) {
        break;
      }
      this.#advance(20_000, 1);
      left -= 20_000;
    }
    this.moments = [];
  }

  step() {
    this.isRunning = false;
    this.visited = [];
    if (!this.isWaiting && !this.isOver) this.#advance(1, 1);
  }

  back() {
    this.isRunning = false;
    this.stoppedAt = null;
    this.visited = [];
    const target = this.frame.cycles - 1;
    while (this.moments.length && this.moments.at(-1).cycles > target) this.moments.pop();
    const moment = this.moments.at(-1);
    if (!moment) return false;
    this.#restore(moment);
    if (target > moment.cycles) {
      this.frame = this.machine.advance(target - moment.cycles, { input: moment.input });
      this.screen = moment.screen + this.frame.output;
    } else {
      this.moments.pop();
      this.frame = this.machine.advance(0);
      this.pending = moment.input;
    }
    return true;
  }

  #rewind() {
    const moment = this.moments.pop();
    if (!moment) return false;
    this.#restore(moment);
    this.frame = this.machine.advance(0);
    this.pending = moment.input;
    this.visited = [this.at];
    return true;
  }

  #restore(moment) {
    this.machine.state = moment.state;
    this.screen = moment.screen;
    this.pending = "";
    this.line = "";
    this.script = [];
  }

  #typeScript(seconds) {
    if (!this.script.length || !this.isWaiting) return false;
    this.typed += seconds * TYPED_PER_SECOND * Math.max(1, this.script[0].length / 12);
    const count = Math.min(Math.floor(this.typed), this.script[0].length + 1);
    if (count > this.script[0].length) {
      this.line = this.script.shift();
      this.typed = 0;
      this.enter();
    } else {
      this.line = this.script[0].slice(0, count);
    }
    return true;
  }

  #advance(cycles, slices) {
    this.stoppedAt = null;
    this.moments.push({
      state: this.machine.state, input: this.pending, cycles: this.frame.cycles, screen: this.screen,
    });
    if (this.moments.length > MOMENTS) this.moments.shift();
    let left = cycles;
    for (let slice = slices; slice > 0; slice -= 1) {
      const part = Math.ceil(left / slice);
      this.frame = this.machine.advance(part, { input: this.pending, breakpoints: this.breakpoints });
      this.pending = "";
      this.screen = (this.screen + this.frame.output).slice(-SCREEN);
      this.visited.push(this.at);
      left -= part;
      const isHere = this.breakpoints.has(this.at);
      if (this.frame.stop === "Breakpoint" || (this.frame.stop === "Cycles" && isHere)) {
        this.isRunning = false;
        this.stoppedAt = this.row?.line ?? null;
        return;
      }
      if (this.frame.stop !== "Cycles") return;
    }
  }
}
