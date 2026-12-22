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

`check` reports the number of image words, worst-case reserved stack, zero-initialized storage (`bss`), remaining free words and whether the image fits a 446-word [application file](storage.md#installing-a-program). For larger installations it reports the number of 64-word disk slots including the two header words. The source loader recognizes `.wick` in `asm`, `list`, `os`, `pack`, `debug-os` and `disk install`. Use the OS commands for execution because system calls require a user context.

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

A file contains up to 32 functions. `main` returns a `u16` exit word and takes either no arguments or a single `u16` argument. Its initial value is zero on a normal boot. Set it from the shell with `run NAME N` or from a parent with [spawn or launch](kernel.md#starting-and-joining-tasks). Other functions take up to three named scalar parameters. Omit the result type for a function returning no value. Forward calls are allowed. The compiler rejects direct and indirect recursion, calls to `main`, paths missing a return and statements after an unconditional transfer.

Use `let` for immutable bindings and `var` for mutable ones. Both require an initializer. The compiler infers a type unless one is specified, as in `var offset: i16 = -10;`. Parameters are immutable. Names are local to the block that introduced them. A name already in scope cannot be redeclared. Each function can have 16 simultaneous parameters and locals. Function names starting with `__w` are reserved for the linker.

Statements end with a semicolon. Use braces on `while`, `if` and `else`, or follow `else` with another `if`. The test must be a `bool`. Use `break` to leave the innermost loop and `continue` to test it again. A standalone call discards its result. A double slash introduces a line remark.

### Counted loops

```text
buffer line[5] = "abcde";
fn main() -> u16 {
    for i in 0..len(line) {
        if i == 2 { continue; }
        line[i] = line[i] - 32;
    }
    return write(line, len(line));
}
```

This prints `ABcDE`. The endpoints of `for i in first..stop` must be `u16`. They are evaluated once, left to right, before `i` comes into scope. The loop visits the integers from `first` up to but excluding `stop`. A descending or empty range runs no iterations. The highest value it can visit is 65534. A `continue` advances the iterator before testing the limit, and `break` exits the innermost loop.

The iterator is immutable and visible only inside the loop. A runtime stop value consumes a second slot, hidden from the debugger. You can group statements inside a standalone pair of braces to release local slots before the next operation. The words `for` and `in` are reserved.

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

## Word buffers

A module can declare up to 32 fixed-size word buffers. They are shared between the functions of that one task. Another task loaded from the same file gets a private copy.

```text
buffer history[8];
buffer banner[4] = "HIGH";
buffer levels[4] = [8, 3, 5, 1];

fn main() -> u16 {
    var i = 0;
    while i < len(levels) {
        history[i] = (1 << levels[i]) - 1;
        i = i + 1;
    }
    write(banner, len(banner));
    return scan(history);
}
```

A buffer has 1–512 unsigned words. A literal list or a quoted byte string supplies exactly that many initial values. It occupies space in the load image. Without an initializer the kernel's zeroed task memory supplies the storage after the image. `check` includes it in `bss`, and the compiler reserves space for the deepest call before accepting the layout. Buffers have symbol names in the listing's assembly and in the debugger. Inspect the first example with `buffer 1:history`, or use `watch write 1:history[7]` to stop on a specific element. The [installed program debugger](debug.md#following-an-installed-program) accepts the same commands with a verified Wick source map.

Use `len(buffer)` for its constant capacity. Indexing starts at zero and takes an unsigned expression. Out-of-range constants are compile errors. A bad dynamic index exits with 65533. For `buffer[index] = expression;` the index is checked before evaluating the right side. The compiler may omit a check when a mask or loop comparison proves the entire index range fits.

## Kernel calls

Scalar functions in this table use `u16` arguments and return `u16` unless indicated. Error words pass through from the [service table](kernel.md#calls).

| Call | Effect |
| --- | --- |
| `put(c)`, `get()` | Write a low byte or read a byte, with 65535 on failure or empty input |
| `print("text")` | Write all bytes in one call, returning the count or 65535 |
| `yield()`, `sleep(cycles)` | Reschedule or wait, both returning no value |
| `pid()`, `ticks()` | Current PID or low clock word |
| `state(pid)` | Task state or 65535 if unavailable |
| `send(pid, word)` | Return zero on delivery, 65534 on full or 65535 on invalid destination |
| `recv()`, `poll()`, `timed(cycles)` | Blocking, nonblocking or timed payload receive |
| `pwm(duty)` | Request 0–64 high cycles per PWM period. Returns zero or 65535 |
| `join(pid)` | Wait for a child and collect its result |
| `launch("name", arg)` | Start an installed child with one unsigned argument. Returns a PID from 1 to 4 or an error word |

The scalar interface exposes the first result word. Poll and timed receive return zero both for a zero payload and for no message. Use a reserved sentinel in your protocol.

### Buffer services

For `read_file`, `put_file`, `remove_file` and `launch`, supply either a quoted name or a buffer of at least seven words. A name uses one through six ASCII codes in the range 33–126 followed by a zero. The compiler terminates literals. For runtime names the kernel checks the words before touching the destination. A name obtained by `list_file` is ready to use. The [editor](editor.md) builds its own name with `get()`. All results are unsigned words, including [file error codes](kernel.md#file-services).

| Call | Effect |
| --- | --- |
| `write(buf, n)` | Write the first n low bytes in a single serial transfer |
| `scan(buf)` | Display the first eight words as row patterns |
| `sample(buf, channel, interval)` | Read eight 10-bit codes. Returns 8 or 65535 |
| `stroke(buf, n)` | Send 1–32 [step commands](kernel.md#plotter-services). Return the fault mask or 65535 on invalid input |
| `pen()` | Read the plotter position, column in the low byte and row in the high byte |
| `read_file("name", buf)` | Load the file if it fits the buffer, up to 448 words |
| `list_file(slot, buf)` | Fill seven words with the padded name and return the file length |
| `put_file("name", buf, n)` | Replace an entire file with the first n words, up to 448 |
| `remove_file("name")` | Delete the named file |
| `spawn(buf, n, arg)` | Start n machine words from the buffer in a separate page with arg in r0 |

The [measurement driver](kernel.md#measurement-services) accepts channel numbers 0–3 and intervals 4–512. The compiler rejects constant settings outside the hardware limits. Dynamic settings are checked by the kernel.

The [vector example](../examples/wick/plot.wick) fills a pulse buffer before each stroke. A constant length must fit the buffer and be in 1–32. A dynamic length above either upper bound exits with 65533. A dynamic zero reaches the driver and returns 65535.

The compiler selects the extended read and write calls for buffers above 64 words. Static buffer sizes must cover each fixed transfer. Dynamic lengths above capacity exit with 65533 before the system call. A file larger than the supplied read capacity returns 65532 without a partial copy. The compiler checks the span passed to `spawn`. The child executes its contents as machine code under normal user restrictions.

## Inspect the compiler output

```sh
mise run run -- list examples/wick/slots.wick
mise run run -- debug-os --input abc examples/wick/stream.wick examples/wick/meter.wick -- 'break 2:decimal' go 'regs 2' clear go uart
```

The [debugger](debug.md#following-wick-source) stops in PID 2 at the start of `decimal`. To inspect caller locals, use `stack 2` and `locals 2 1`. Append `-i` to enter the debugger at the end of a command list. Listings and debug positions show original source lines. Shared runtime instructions are marked `[runtime]` in listings. Assembly exported by `compile` retains function names. Reassembling the text assigns assembly line numbers.

The calling convention uses r0 through r2 for arguments and scratch values, r0 for the result, r3 through r5 for preserved local slots, r6 for the descending stack and r7 for the link. Further locals spill to the stack. The compiler includes each callee's maximum stack use at its call sites. It emits short conditional branches where possible and widens distant transfers by inverting the condition over a jump. Constant expressions fold according to guest arithmetic. The compiler checks all branches, then drops calls from discarded branches and known-empty loops. Constant locals remain visible in the debugger without consuming registers or spill slots. A fixed upper bound can remove index checks when every reachable index fits. Adjacent reads and stores can then use one computed address. Text literals with identical spellings share storage.

Wick accepts at most 16 KiB, 4096 tokens and 64 bytes per name. The parser bounds expression nesting at 24, statement nesting at 16 and syntax tree height at 32. Each program including data and reserved stack must fit a 512-word page. A loadable image contains no host code or interpreter for Wick.
