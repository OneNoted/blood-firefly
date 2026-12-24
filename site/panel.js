const WORDS = 4096;
const SIDE = 64;

export class Lights {
  constructor(panel) {
    this.panel = panel;
    this.cells = Array.from({ length: 64 }, () => document.createElement("i"));
    this.levels = [];
    panel.append(...this.cells);
  }

  show(levels) {
    levels.forEach((level, index) => {
      if (this.levels[index] !== level) this.cells[index].style.setProperty("--level", level / 8);
    });
    this.levels = levels;
  }

  describe() {
    const rows = Array.from({ length: 8 }, (_, y) => this.levels.slice(y * 8, y * 8 + 8).filter(Boolean).length);
    const lit = rows.reduce((sum, count) => sum + count, 0);
    this.panel.setAttribute("aria-label", `Light panel, 8 by 8, ${lit} lit. From the top row: ${rows.join(", ")}`);
  }
}

export class Memory {
  constructor(canvas, readout) {
    this.canvas = canvas;
    this.readout = readout;
    canvas.width = SIDE;
    canvas.height = SIDE;
    this.context = canvas.getContext("2d");
    this.image = this.context.createImageData(SIDE, SIDE);
    this.words = new Uint16Array(WORDS);
    this.heat = new Float32Array(WORDS);
    this.hovered = null;
    const style = getComputedStyle(canvas);
    const color = (name) => style.getPropertyValue(name).trim().match(/[0-9a-f]{2}/gi).map((part) => parseInt(part, 16));
    [this.empty, this.full, this.hot] = [color("--empty"), color("--straw"), color("--light")];
    canvas.addEventListener("pointermove", (event) => {
      const box = canvas.getBoundingClientRect();
      const place = (at, size) => Math.max(0, Math.min(SIDE - 1, Math.floor((at / size) * SIDE)));
      this.hovered = place(event.clientY - box.top, box.height) * SIDE + place(event.clientX - box.left, box.width);
      this.#read();
    });
    canvas.addEventListener("pointerleave", () => {
      this.hovered = null;
      this.#read();
    });
  }

  replace(words) {
    this.words = words;
    this.heat.fill(0);
    this.#draw();
  }

  show(words) {
    for (let at = 0; at < WORDS; at += 1) {
      this.heat[at] = words[at] === this.words[at] ? this.heat[at] * 0.9 : 1;
    }
    this.words = words;
    this.#draw();
  }

  cool() {
    if (!this.heat.some((value) => value > 0.02)) return;
    for (let at = 0; at < WORDS; at += 1) this.heat[at] *= 0.9;
    this.#draw();
  }

  #draw() {
    const { data } = this.image;
    for (let at = 0; at < WORDS; at += 1) {
      const word = this.words[at];
      const fill = word ? 0.3 + 0.5 * ((word & 15) / 15) : 0;
      for (let part = 0; part < 3; part += 1) {
        const calm = this.empty[part] + (this.full[part] - this.empty[part]) * fill;
        data[at * 4 + part] = calm + (this.hot[part] - calm) * this.heat[at];
      }
      data[at * 4 + 3] = 255;
    }
    this.context.putImageData(this.image, 0, 0);
    this.#read();
  }

  #read() {
    if (this.hovered === null) {
      this.readout.textContent = "4,096 words of memory";
      return;
    }
    const word = this.words[this.hovered];
    const letter = word > 32 && word < 127 ? ` ${String.fromCharCode(word)}` : "";
    this.readout.textContent = `${hex(this.hovered)} holds ${hex(word)}${letter}`;
  }
}

export const hex = (value) => value.toString(16).padStart(4, "0");
