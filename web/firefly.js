const encoder = new TextEncoder();
const decoder = new TextDecoder();
const ALIGNMENT = 16;
const FIRST_ANSWER = 1 << 16;

export async function openFirefly(source) {
  const bytes = await source;
  const { instance } = bytes instanceof Response
    ? await WebAssembly.instantiateStreaming(bytes)
    : await WebAssembly.instantiate(bytes);
  return new Firefly(instance.exports);
}

export class Machine {
  constructor(firefly, state) {
    this.firefly = firefly;
    this.state = state;
  }

  install(name, source, { wick = false } = {}) {
    return this.#change("firefly_install", name, source, wick ? 1 : 0);
  }

  putFile(name, content) {
    return this.#change("firefly_put_file", name, content);
  }

  signal(waveform) {
    return this.#change("firefly_signal", waveform);
  }

  endInput() {
    return this.#change("firefly_end_input");
  }

  advance(cycles, { input = "", breakpoints = [] } = {}) {
    return this.#change("firefly_advance", input, cycles, Uint32Array.from(breakpoints));
  }

  peek(address, count) {
    return this.firefly.peek(this.state, address, count);
  }

  snapshot() {
    return new Machine(this.firefly, this.state);
  }

  #change(name, ...rest) {
    const { answer, state } = this.firefly.call(name, this.state, ...rest);
    this.state = state;
    return answer;
  }
}

export class Firefly {
  #exports;
  #capacity = FIRST_ANSWER;

  constructor(exports) {
    this.#exports = exports;
    exports.__wasm_call_ctors?.();
  }

  load(source, { wick = false, kernel = wick } = {}) {
    const { answer, state } = this.call("firefly_load", source, wick ? 1 : 0, kernel ? 1 : 0);
    return { program: answer, machine: new Machine(this, state) };
  }

  shell() {
    return new Machine(this, this.call("firefly_shell").state);
  }

  peek(state, address, count) {
    return this.#with([state], count * 2, (args, at) => {
      const read = this.#exports.firefly_peek(...args, address, at, count) >>> 0;
      return new Uint16Array(this.#exports.memory.buffer, at, read).slice();
    });
  }

  call(name, ...values) {
    return this.#with(values, this.#capacity, (args, at) => {
      const size = this.#exports[name](...args, at, this.#capacity) >>> 0;
      if (size > this.#capacity) {
        this.#capacity = size * 2;
        return this.call(name, ...values);
      }
      const view = new DataView(this.#exports.memory.buffer, at, size);
      const end = 4 + view.getUint32(0, true);
      const reply = JSON.parse(decoder.decode(new Uint8Array(view.buffer, at + 4, end - 4)));
      if (reply.error) throw Object.assign(new Error(reply.error.message), { line: reply.error.line });
      return { answer: reply.ok, state: new Uint8Array(view.buffer, at + end, size - end).slice() };
    });
  }

  #with(values, room, run) {
    const { blood_alloc, blood_free, memory } = this.#exports;
    const blocks = [];
    const reserve = (size) => {
      const at = blood_alloc(size, ALIGNMENT) >>> 0;
      if (!at) throw new Error("out of memory");
      blocks.push([at, size]);
      return at;
    };
    const args = values.flatMap((value) => {
      if (typeof value === "number") return [value];
      const data = typeof value === "string" ? encoder.encode(value) : value;
      if (data.byteLength === 0) return [0, 0];
      const at = reserve(data.byteLength);
      new Uint8Array(memory.buffer).set(new Uint8Array(data.buffer, data.byteOffset, data.byteLength), at);
      return [at, data.length];
    });
    try {
      return run(args, reserve(room));
    } finally {
      for (const [at, size] of blocks) blood_free(at, size);
    }
  }
}
