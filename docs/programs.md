# Programs for an eight-row display

The first two programs run as ordinary assembly tasks. They fit in [one application file](storage.md#installing-a-program), read named data through system calls and hand eight computed words to the [scan driver](kernel.md#bulk-device-calls).

```sh
mise run run -- disk new panel.img
mise run run -- disk install panel.img bars examples/os/bars.ff
mise run run -- disk install panel.img colony examples/os/colony.ff
mise run run -- shell --disk panel.img 'put levels 21438567' 'run bars'
```

## Eight independent levels

[Bars](../examples/os/bars.ff) takes eight digits from the file `levels`. A zero leaves a column dark and an eight fills it. The program builds the rows one column at a time by shifting each existing row left and inserting a bit whenever the input reaches that row's height. For the input above, the top row has a single lit cell at column five, and the bottom row is full.

Try `put levels 88001850` for two adjacent full columns and a gap. A missing file, a length other than eight or a character outside 0–8 produces `exit 1` before the display changes.

## A history that survives reboot

```sh
mise run run -- shell --disk panel.img 'run colony' 'run colony' 'run colony'
mise run run -- shell --disk panel.img 'run colony'
mise run run -- shell --disk panel.img 'rm cells' 'run colony'
```

[Colony](../examples/os/colony.ff) adds one generation of elementary cellular automaton Rule 110 to the bottom of the display on every invocation. It starts with one lit cell and uses the left and right edges as neighbors. After three invocations, the bottom four rows show the seed followed by three generations. Starting another shell advances the same colony. Removing `cells` resets it.

The task reads the eight saved rows into words 120–127. It duplicates the low byte of word 127 in both halves of a register, rotates copies in opposite directions and computes the next eight cells at once. For a neighborhood of left, center and right bits, the new bit is `(center OR right) XOR (left AND center AND right)`. Writing the result to word 128 makes words 121–128 the new frame without a copy loop. The task saves this slice and then requests a scan.

An existing history must contain exactly eight words. A bad length returns 1 and leaves the file intact. A read-only disk returns the write service's error 65530. The display changes only after the guest write succeeds.

The independent check in `tests/applications.py` indexes the bits of 110 by neighborhood value, compares every rendered cell and unpacks the saved sector after successive boots.

## Wick display tasks

```sh
mise run run -- disk install panel.img ripple examples/wick/ripple.wick
mise run run -- shell --disk panel.img 'run ripple' 'run ripple' 'run ripple'
mise run run -- check examples/wick/ripple.wick
```

[Ripple](../examples/wick/ripple.wick) stores eight words in `rows`. It discards the oldest word and appends `(5 × newest + 1) modulo 256`. Starting from an empty history, the first three launches light the bottom rows with 1, 6 and 31. The 60-word image fits in one file. Its eight-word scratch buffer lives in zeroed task memory. Use a fresh disk for the next program so it starts with no saved cells.

```sh
mise run run -- disk new life.img
mise run run -- check examples/wick/life.wick
mise run run -- disk install life.img glide examples/wick/life.wick
mise run run -- shell --disk life.img 'run glide'
mise run run -- shell --disk life.img 'run glide'
mise run run -- disk check life.img
```

The program uses four disk slots and its saved rows use a fifth. Keep the executable name `glide` distinct from the data name `life`. [Life](../examples/wick/life.wick) creates a five-cell glider on the first run. Each subsequent boot advances one generation and saves the eight rows in `life`. It treats the top and bottom as neighbors, as well as the left and right edges.

The update operates on all eight columns simultaneously. Two rotated copies of a row supply its horizontal neighbors. The top and bottom triples each produce a parity mask and a majority mask. The two middle neighbors use XOR and AND. Adding those three parity masks yields the overall odd bit and a carry. Exactly one of the three high bits and the carry must be set for a neighbor count of two or three. Intersect that mask with `odd OR current` to implement birth at three and survival at two or three.

On a bad length or a saved value above 255, the task exits without replacing the file or scanning a partial frame. The independent model in `tests/pixels.py` walks all eight neighbors of each cell and compares the panel and saved words across boots.
