const CELLS = 32;
const LONGEST_STROKE = 18;
const DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUV";

export class Paper {
  constructor(canvas, onStroke) {
    this.canvas = canvas;
    this.context = canvas.getContext("2d");
    this.pencil = [];
    this.stroke = null;
    this.isOpen = false;
    const style = getComputedStyle(canvas);
    this.ink = style.getPropertyValue("--soot");
    this.lead = style.getPropertyValue("--rose");
    this.grid = style.getPropertyValue("--grid");
    canvas.addEventListener("pointerdown", (event) => this.#begin(event));
    canvas.addEventListener("pointermove", (event) => this.#follow(event));
    canvas.addEventListener("pointerup", () => this.#end(onStroke));
    canvas.addEventListener("pointercancel", () => this.#end(onStroke));
    new ResizeObserver(() => this.#fit()).observe(canvas);
  }

  show(sheet) {
    this.sheet = sheet;
    this.#draw();
  }

  forget() {
    this.pencil = [];
  }

  #fit() {
    const { width } = this.canvas.getBoundingClientRect();
    const size = Math.round(width * Math.min(devicePixelRatio, 3));
    if (!size) return;
    this.canvas.width = size;
    this.canvas.height = size;
    this.#draw();
  }

  #cell(event) {
    const box = this.canvas.getBoundingClientRect();
    const place = (at, size) => Math.max(0, Math.min(CELLS - 1, Math.floor((at / size) * CELLS)));
    return [place(event.clientX - box.left, box.width), place(event.clientY - box.top, box.height)];
  }

  #begin(event) {
    if (!this.isOpen || event.button) return;
    event.preventDefault();
    this.canvas.setPointerCapture(event.pointerId);
    this.stroke = [this.#cell(event)];
    this.pencil.push(this.stroke);
    this.#draw();
  }

  #follow(event) {
    if (!this.stroke) return;
    for (const each of event.getCoalescedEvents?.() ?? [event]) {
      const cell = this.#cell(each);
      const last = this.stroke.at(-1);
      if (cell[0] !== last[0] || cell[1] !== last[1]) this.stroke.push(cell);
    }
    this.#draw();
  }

  #end(onStroke) {
    if (!this.stroke) return;
    const points = shorten(this.stroke);
    this.pencil[this.pencil.length - 1] = points;
    this.stroke = null;
    this.#draw();
    onStroke(pathOf(points));
  }

  #draw() {
    if (!this.sheet) return;
    const { context: pen, sheet } = this;
    const size = this.canvas.width / CELLS;
    const middle = (cell) => (cell + 0.5) * size;
    pen.clearRect(0, 0, this.canvas.width, this.canvas.height);
    pen.fillStyle = this.grid;
    for (let y = 0; y < CELLS; y += 1) {
      for (let x = 0; x < CELLS; x += 1) {
        pen.beginPath();
        pen.arc(middle(x), middle(y), size * 0.07, 0, 7);
        pen.fill();
      }
    }
    pen.lineCap = "round";
    pen.lineJoin = "round";
    pen.strokeStyle = this.lead;
    pen.lineWidth = size * 0.4;
    for (const points of this.pencil) {
      pen.beginPath();
      pen.moveTo(middle(points[0][0]), middle(points[0][1]) + 0.01);
      for (const [x, y] of points) pen.lineTo(middle(x), middle(y));
      pen.stroke();
    }
    const has = (x, y) => x >= 0 && y >= 0 && x < CELLS && y < CELLS && (sheet.rows[y] >>> (CELLS - 1 - x)) & 1;
    pen.strokeStyle = this.ink;
    pen.lineWidth = size * 0.62;
    pen.beginPath();
    for (let y = 0; y < CELLS; y += 1) {
      for (let x = 0; x < CELLS; x += 1) {
        if (!has(x, y)) continue;
        pen.moveTo(middle(x), middle(y));
        pen.lineTo(middle(x) + 0.01, middle(y));
        const joins = [
          [1, 0, true], [0, 1, true],
          [1, 1, !has(x + 1, y) && !has(x, y + 1)], [-1, 1, !has(x - 1, y) && !has(x, y + 1)],
        ];
        for (const [dx, dy, isFree] of joins) {
          if (!isFree || !has(x + dx, y + dy)) continue;
          pen.moveTo(middle(x), middle(y));
          pen.lineTo(middle(x + dx), middle(y + dy));
        }
      }
    }
    pen.stroke();
  }
}

export function shorten(stroke) {
  for (let slack = 0.6; ; slack *= 1.3) {
    const points = straighten(stroke, slack);
    if (points.length <= LONGEST_STROKE) return points;
  }
}

function straighten(points, slack) {
  if (points.length < 3) return points;
  const [a, b] = [points[0], points.at(-1)];
  const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
  let far = 0;
  let at = 0;
  for (let i = 1; i < points.length - 1; i += 1) {
    const [x, y] = [points[i][0] - a[0], points[i][1] - a[1]];
    const gap = length ? Math.abs(x * (b[1] - a[1]) - y * (b[0] - a[0])) / length : Math.hypot(x, y);
    if (gap > far) [far, at] = [gap, i];
  }
  if (far <= slack) return [a, b];
  return [...straighten(points.slice(0, at + 1), slack), ...straighten(points.slice(at), slack).slice(1)];
}

export function pathOf(points) {
  const place = ([x, y]) => DIGITS[x] + DIGITS[y];
  const rest = points.length > 1 ? points.slice(1) : points;
  return `M${place(points[0])}${rest.map((point) => `L${place(point)}`).join("")}`;
}
