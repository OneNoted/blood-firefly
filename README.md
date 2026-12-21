# Firefly

Firefly is a headless, word-addressed 16-bit computer implemented in Blood. Its eight registers, 4,096 words of RAM and deterministic clock fit in a single machine value. You can step it one instruction at a time or run a fixed budget.

## Try it

Install [mise](https://mise.jdx.dev/). It builds the pinned [Transfusion](https://github.com/AfkaraLP/transfusion) interpreter once.

```sh
mise install
mise run test
mise run run -- hex 10 2000 0003 31ff 82fe 0000
```

This loads 3 into r0, subtracts 1, branches back while the result is nonzero and halts after eight cycles. The final PC is 0005 and the zero and carry flags are set. Try a budget of 3 to stop at the second iteration.

Supply one to four hexadecimal digits per word and a decimal budget from 1 to 100000. The process exits with 0 on halt, 1 on a machine fault, 2 on invalid input and 3 when the budget expires. See the [instruction set](docs/isa.md) to encode other programs.

## Assemble and run

```sh
mise run run -- asm examples/divmod.ff
mise run run -- run examples/divmod.ff
mise run run -- run examples/sort.ff 500
```

The assembler prints words suitable for `hex`. The `run` command loads them directly, with a default budget of 10000 cycles. The [division routine](examples/divmod.ff) divides 56789 by 123, leaving the quotient 01cd in r2 and the remainder 0056 in r3. The [insertion sort](examples/sort.ff) orders signed words in RAM and returns the minimum and maximum in r0 and r1.
