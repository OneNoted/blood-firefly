const WORDS = {
  wick: /("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])+')|\b(fn|let|var|while|for|in|if|else|return|break|continue|buffer|true|false)\b|\b(0b[01]+|0x[0-9a-fA-F]+|\d+)\b/g,
  ff: /("(?:\\.|[^"\\])*")|(^\s*[A-Za-z_]\w*:|\.[a-z]+)|\b(0b[01]+|0x[0-9a-fA-F]+|\d+)\b/gm,
};
const KINDS = ["text", "word", "number"];

export class Listing {
  constructor({ source, paint, gutter, scroller }, onEdit, onStop) {
    this.source = source;
    this.paint = paint;
    this.gutter = gutter;
    this.scroller = scroller;
    this.stops = new Set();
    this.heat = [];
    source.addEventListener("input", () => {
      this.#dress();
      onEdit(source.value);
    });
    source.addEventListener("keydown", (event) => {
      if (event.key !== "Tab" || event.shiftKey || event.ctrlKey || event.altKey) return;
      event.preventDefault();
      document.execCommand("insertText", false, "    ");
    });
    gutter.addEventListener("click", (event) => {
      const line = Number(event.target.dataset.line);
      if (line) onStop(line);
    });
  }

  open(file) {
    this.kind = file.name.split(".").at(-1);
    this.source.value = file.text;
    this.source.setAttribute("aria-label", `Source of ${file.name}`);
    this.problem = null;
    this.#dress();
    const first = file.first ? file.text.indexOf(file.first) : 0;
    this.source.setSelectionRange(first, first);
    this.scroller.scrollTo({ left: 0, top: (this.caretLine - 1) * this.height });
  }

  get height() {
    return parseFloat(getComputedStyle(this.paint).lineHeight);
  }

  get caretLine() {
    return this.source.value.slice(0, this.source.selectionStart).split("\n").length;
  }

  mark(stops, problem) {
    this.stops = stops;
    this.problem = problem;
    this.#number();
  }

  glow(lines, follow) {
    for (const [line, value] of this.heat.entries()) {
      if (value) this.#warm(line, value < 0.06 ? 0 : value * 0.86);
    }
    for (const line of lines) this.#warm(line, 1);
    const last = lines.at(-1);
    if (!follow || !last) return;
    const top = (last - 1) * this.height;
    const { scrollTop, clientHeight } = this.scroller;
    if (top < scrollTop + this.height || top > scrollTop + clientHeight - 3 * this.height) {
      this.scroller.scrollTop = top - clientHeight / 2;
    }
  }

  #warm(line, value) {
    this.heat[line] = value;
    this.gutter.children[line - 1]?.style.setProperty("--heat", value.toFixed(2));
  }

  #dress() {
    const text = this.source.value;
    const parts = [];
    let at = 0;
    const words = WORDS[this.kind];
    if (words) {
      for (const match of text.matchAll(words)) {
        parts.push(text.slice(at, match.index));
        const span = document.createElement("span");
        span.className = KINDS[match.slice(1).findIndex(Boolean)];
        span.textContent = match[0];
        parts.push(span);
        at = match.index + match[0].length;
      }
    }
    parts.push(`${text.slice(at)}\n`);
    this.paint.replaceChildren(...parts);
    this.#number();
  }

  #number() {
    const count = this.source.value.split("\n").length;
    while (this.gutter.children.length > count) this.gutter.lastChild.remove();
    while (this.gutter.children.length < count) {
      const cell = document.createElement("span");
      cell.dataset.line = this.gutter.children.length + 1;
      cell.textContent = cell.dataset.line;
      this.gutter.append(cell);
    }
    for (const [index, cell] of [...this.gutter.children].entries()) {
      cell.classList.toggle("stop", this.stops.has(index + 1));
      cell.classList.toggle("problem", this.problem === index + 1);
    }
  }
}
