# Wick

Wick compiles a typed source file into a Firefly task. The result runs on the [guest kernel](kernel.md). Every instruction in the generated program is available as ordinary Firefly assembly.

## Follow two processes

```sh
mise run run -- os 20000 --input 'one two three' examples/wick/stream.wick examples/wick/meter.wick
mise run run -- check examples/wick/meter.wick
mise run run -- compile examples/wick/meter.wick > meter.ff
mise run run -- os 20000 --input 'one two three' examples/wick/stream.wick meter.ff
```

[Stream](../examples/wick/stream.wick) sends bytes to PID 2 and closes the stream with a word of 65535. It yields and retries on a full mailbox. [Meter](../examples/wick/meter.wick) prints newline, word and byte counts. Both commands print `0 3 13` and both tasks return 13. Meter recognizes ASCII space and byte values 9 through 13 as separators. A non-ASCII input character may contribute several UTF-8 bytes.

`check` reports the number of image words, worst-case reserved stack, remaining free words and whether the image fits a 62-word [application file](storage.md#installing-a-program). The source loader recognizes `.wick` in `asm`, `list`, `os`, `pack`, `debug-os` and `disk install`. Use the OS commands for execution because system calls require a user context.

## Install a process inspector

```sh
mise run run -- disk new tools.img
mise run run -- disk install tools.img slots examples/wick/slots.wick
mise run run -- shell --ro tools.img 'run slots'
```

[Slots](../examples/wick/slots.wick) queries PIDs 1 through 4 at runtime. Expect `slots 471.` when launched from the shell. The shell is receiving (4), its service is joining (7), the inspector itself is ready (1), and the last slot is unused. Compare a boot with only the inspector.

```sh
mise run run -- os 3000 examples/wick/slots.wick
```

## Write a task

```text
fn main() -> u16 {
    var count = 0;
    while count < 8 {
        let c = get();
        if c == 65535 { break; }
        put(upper(c));
        count = count + 1;
    }
    return count;
}

fn upper(c: u16) -> u16 {
    if c >= 'a' && c <= 'z' { return c - 32; }
    return c;
}
```

A file contains up to 32 functions. `main` returns a `u16` exit word and takes either no arguments or a single `u16` argument. Its initial value is zero on a normal boot. An assembly parent can set it through the [spawn service](kernel.md). Other functions take up to three named scalar parameters. Omit the result type for a function returning no value. Forward calls are allowed. The compiler rejects direct and indirect recursion, calls to `main`, paths missing a return and statements after an unconditional transfer.

Use `let` for immutable bindings and `var` for mutable ones. Both require an initializer. The compiler infers a type unless one is specified, as in `var offset: i16 = -10;`. Parameters are immutable. Names are local to the block that introduced them. A name already in scope cannot be redeclared. Each function can have 16 simultaneous parameters and locals. Function names starting with `__w` are reserved for the linker.

Statements end with a semicolon. Use braces on `while`, `if` and `else`, or follow `else` with another `if`. The test must be a `bool`. Use `break` to leave the innermost loop and `continue` to test it again. A standalone call discards its result. A double slash introduces a line remark.

## Values and operators

- `u16` is an unsigned word. Literals are decimal, `0x` hexadecimal, `0b` binary or a single quoted byte.
- `i16` interprets the same bits as a signed two’s complement word. A negative literal is signed. A positive literal defaults to `u16` unless a signed type is expected. Give the left operand the intended type because it determines the expected type of the right.
- `bool` has values `true` and `false`. Use `u16(flag)` for one or zero. Conversion between `u16` and `i16` preserves all bits.
- A double quoted string is allowed as the argument of `print`. Text and character literals support the [assembler escapes](isa.md#text-data). Characters also accept an escaped single quote.

From lowest to highest precedence, binary operators group as follows.

| Operation | Operators |
| --- | --- |
| Logical disjunction | `\|\|` |
| Logical conjunction | `&&` |
| Bitwise or | `\|` |
| Exclusive or | `^` |
| Bitwise and | `&` |
| Equality | `==` `!=` |
| Ordering | `<` `<=` `>` `>=` |
| Shifts | `<<` `>>` |
| Additive | `+` `-` |
| Multiplicative | `*` `/` `%` |

Binary operators associate to the left. Unary `!`, `~` and signed negation bind most tightly. Evaluate operands and arguments left to right. Logical operators skip the right operand when the left determines the result. Integer arithmetic wraps to 16 bits. Shift counts are unsigned and use their low four bits. Right shift sign-extends `i16`. Division and remainder accept `u16` only. A constant zero divisor fails compilation. A dynamic zero divisor terminates the task with exit word 65534.

## Kernel calls

Functions in this table use `u16` arguments and return `u16` unless indicated. Error words pass through from the [service table](kernel.md#calls).

| Call | Effect |
| --- | --- |
| `put(c)`, `get()` | Write a low byte or read a byte, with 65535 on failure or empty input |
| `print("text")` | Write all bytes in one call, returning the count or 65535 |
| `yield()`, `sleep(cycles)` | Reschedule or wait, both returning no value |
| `pid()`, `ticks()` | Current PID or low clock word |
| `state(pid)` | Task state or 65535 if unavailable |
| `send(pid, word)` | Return zero on delivery, 65534 on full or 65535 on invalid destination |
| `recv()`, `poll()`, `timed(cycles)` | Blocking, nonblocking or timed payload receive |
| `join(pid)` | Wait for a child and collect its result |

The scalar interface exposes the first result word. Poll and timed receive return zero both for a zero payload and for no message. Use a reserved sentinel in your protocol.

## Inspect the compiler output

```sh
mise run run -- list examples/wick/slots.wick
mise run run -- debug-os --input abc examples/wick/stream.wick examples/wick/meter.wick -- 'break 2:decimal' go 'regs 2' clear go uart
```

The [debugger](debug.md) stops in PID 2 at the start of `decimal`. Listings and debug positions show original source lines. Shared runtime instructions are marked `[runtime]` in listings. Assembly exported by `compile` retains function names. Reassembling the text assigns assembly line numbers.

The calling convention uses r0 through r2 for arguments and scratch values, r0 for the result, r3 through r5 for preserved local slots, r6 for the descending stack and r7 for the link. Further locals spill to the stack. The compiler includes each callee's maximum stack use at its call sites. It emits short conditional branches where possible and widens distant transfers by inverting the condition over a jump. Constant expressions fold according to guest arithmetic. Text literals with identical spellings share storage.

Wick accepts at most 16 KiB, 4096 tokens and 64 bytes per name. The parser bounds expression nesting at 24, statement nesting at 16 and syntax tree height at 32. Each program including data and reserved stack must fit a 512-word page. A loadable image contains no host code or interpreter for Wick.
