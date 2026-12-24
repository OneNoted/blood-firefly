const ROWS = ["1234567890⌫", "qwertyuiop+", "asdfghjkl⏎", "⇧zxcvbnm.-⇧", "␣←↑↓→"];
const NAMES = {
  "⌫": ["Del", "Backspace"], "⏎": ["Return", "Enter"], "⇧": ["Shift", "Shift"], "␣": ["Space", " "],
  "←": ["Left", "ArrowLeft"], "↑": ["Up", "ArrowUp"], "↓": ["Down", "ArrowDown"], "→": ["Right", "ArrowRight"],
};

export class Keys {
  constructor(board, onKey) {
    this.caps = new Map();
    this.isShifted = false;
    for (const row of ROWS) {
      const line = document.createElement("div");
      line.className = "row";
      for (const sign of row) line.append(this.#cap(sign, onKey));
      board.append(line);
    }
  }

  #cap(sign, onKey) {
    const [name, key] = NAMES[sign] ?? [sign.toUpperCase(), sign];
    const cap = document.createElement("button");
    cap.type = "button";
    cap.tabIndex = -1;
    cap.className = `cap ${name.length > 1 ? name.toLowerCase() : ""}`;
    cap.textContent = key.startsWith("Arrow") ? sign : name;
    if (key.startsWith("Arrow")) cap.setAttribute("aria-label", name);
    const press = () => {
      if (key === "Shift") return this.shift(!this.isShifted);
      onKey(this.isShifted && key.length === 1 ? key.toUpperCase() : key);
      this.shift(false);
    };
    let isPressed = false;
    cap.addEventListener("pointerdown", (event) => {
      isPressed = event.pointerType !== "touch" || cap.classList.contains("wanted");
      if (!isPressed) return;
      event.preventDefault();
      cap.releasePointerCapture?.(event.pointerId);
      press();
    });
    cap.addEventListener("mousedown", (event) => event.preventDefault());
    cap.addEventListener("click", (event) => {
      if (event.detail === 0 || !isPressed) press();
      isPressed = false;
    });
    this.caps.set(key, [...(this.caps.get(key) ?? []), cap]);
    return cap;
  }

  shift(isShifted) {
    this.isShifted = isShifted;
    for (const cap of this.caps.get("Shift")) cap.classList.toggle("pressed", isShifted);
  }

  flash(key) {
    for (const cap of this.caps.get(key.length === 1 ? key.toLowerCase() : key) ?? []) {
      cap.classList.add("pressed");
      setTimeout(() => cap.classList.remove("pressed"), 110);
    }
  }

  light(keys) {
    for (const [key, caps] of this.caps) for (const cap of caps) cap.classList.toggle("wanted", keys.includes(key));
  }
}
