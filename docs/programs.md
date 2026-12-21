# Programs for an eight-row display

Both programs below run as ordinary user tasks. They fit in [one application file](storage.md#installing-a-program), read named data through system calls and hand eight computed words to the [scan driver](kernel.md#bulk-device-calls).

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
