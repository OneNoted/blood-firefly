# Programs for an eight-row display

## Snake

```sh
firefly run examples/snake.ff --cycles 40000 --input sd
```

[Snake](../examples/snake.ff) runs on the bare machine, without the kernel. It is made for [the page](https://onenoted.github.io/blood-firefly/), where the keys arrive while it runs. On the command line all input waits at the port from the start, the snake takes one key per move, and the run ends with status 3 because the game never does.

The keys `w`, `a`, `s` and `d` steer. A key that points straight back is ignored. The dim light is food. Every meal sends a star to the serial port and makes the snake one light longer. The edges are joined. When the snake bites itself or fills all 64 lights it fades from its tail, the line ends and a new game begins.

A position is one word with the row in bits 4 to 6 and the column in bits 0 to 2. Bits 3 and 7 catch the carries, so adding a step and masking with 0x77 also wraps around the edges. The body is a ring of 64 positions. The food appears where the cycle counter points when the snake eats, or at the next free light. Three passes make one picture and only the first contains the food, so it is a third as bright.

## Two programs with files

The next two programs run as ordinary assembly tasks. They fit in [one application file](storage.md#installing-a-program), read named data through system calls and hand eight computed words to the [scan driver](kernel.md#bulk-device-calls).

```sh
firefly disk new panel.img
firefly disk install panel.img bars examples/os/bars.ff
firefly disk install panel.img colony examples/os/colony.ff
firefly shell --disk panel.img 'put levels 21438567' 'run bars'
```

## Eight independent levels

[Bars](../examples/os/bars.ff) takes eight digits from the file `levels`. A zero leaves a column dark and an eight fills it. The program builds the rows one column at a time by shifting each existing row left and inserting a bit whenever the input reaches that row's height. For the input above, the top row has a single lit cell at column five, and the bottom row is full.

Try `put levels 88001850` for two adjacent full columns and a gap. A missing file, a length other than eight or a character outside 0–8 produces `exit 1` before the display changes.

## A history that survives reboot

```sh
firefly shell --disk panel.img 'run colony' 'run colony' 'run colony'
firefly shell --disk panel.img 'run colony'
firefly shell --disk panel.img 'rm cells' 'run colony'
```

[Colony](../examples/os/colony.ff) adds one generation of elementary cellular automaton Rule 110 to the bottom of the display on every invocation. It starts with one lit cell and uses the left and right edges as neighbors. After three invocations, the bottom four rows show the seed followed by three generations. Starting another shell advances the same colony. Removing `cells` resets it.

The task reads the eight saved rows into words 120–127. It duplicates the low byte of word 127 in both halves of a register, rotates copies in opposite directions and computes the next eight cells at once. For a neighborhood of left, center and right bits, the new bit is `(center OR right) XOR (left AND center AND right)`. Writing the result to word 128 makes words 121–128 the new frame without a copy loop. The task saves this slice and then requests a scan.

An existing history must contain exactly eight words. A bad length returns 1 and leaves the file intact. A read-only disk returns the write service's error 65530. The display changes only after the guest write succeeds.

A test in `cli/examples_tests.blood` computes the generations separately and compares the display and the saved rows after every boot.

## A face to start from

```sh
firefly os examples/wick/wink.wick
```

[Wink](../examples/wick/wink.wick) prints a word and shows two pictures in turn, with `sleep` between them. Every 1 in its two buffers is a light. It takes 50 words, so there is room to change it into something else.

## Wick display tasks

```sh
firefly disk install panel.img ripple examples/wick/ripple.wick
firefly shell --disk panel.img 'run ripple' 'run ripple' 'run ripple'
firefly check examples/wick/ripple.wick
```

[Ripple](../examples/wick/ripple.wick) stores eight words in `rows`. It discards the oldest word and appends `(5 × newest + 1) modulo 256`. Starting from an empty history, the first three launches light the bottom rows with 1, 6 and 31. The 60-word image fits in one file. Its eight-word scratch buffer lives in zeroed task memory. Use a fresh disk for the next program so it starts with no saved cells.

```sh
firefly disk new life.img
firefly check examples/wick/life.wick
firefly disk install life.img glide examples/wick/life.wick
firefly shell --disk life.img 'run glide'
firefly shell --disk life.img 'run glide'
firefly disk check life.img
```

The program uses four disk slots and its saved rows use a fifth. Keep the executable name `glide` distinct from the data name `life`. [Life](../examples/wick/life.wick) creates a five-cell glider on the first run. Each subsequent boot advances one generation and saves the eight rows in `life`. It treats the top and bottom as neighbors, as well as the left and right edges.

The update operates on all eight columns simultaneously. Two rotated copies of a row supply its horizontal neighbors. The top and bottom triples each produce a parity mask and a majority mask. The two middle neighbors use XOR and AND. Adding those three parity masks yields the overall odd bit and a carry. Exactly one of the three high bits and the carry must be set for a neighbor count of two or three. Intersect that mask with `odd OR current` to implement birth at three and survival at two or three.

On a bad length or a saved value above 255, the task exits without replacing the file or scanning a partial frame. A property test in `cli/examples_tests.blood` counts all eight neighbors of each cell and compares the panel and the saved words for random boards.
