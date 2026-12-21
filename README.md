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
