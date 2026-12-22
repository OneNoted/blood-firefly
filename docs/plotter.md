# Two-axis plotter

The head moves over a 32 by 32 sheet. A motor accepts one step on a rising edge. Direction changes need time to settle, and a travel stop can prevent one axis from moving while the other completes its step. Firefly models these digital rules in machine cycles. A physical plotter would also have acceleration, inertia, backlash and electrical limits.

## Draw from disk

```sh
mise run run -- disk new studio.img
mise run run -- disk install studio.img plot examples/wick/plot.wick
mise run run -- disk import studio.img path examples/sail.path
mise run run -- shell --ro studio.img 'run plot'
mise run run -- debug-shell --ro studio.img 'feed run plot' 'go 100000' pbm > sail.pbm
```

The first drawing is a sailboat under the sun. The mast begins with a pen-up move to column 15, row 23. The final wave ends at (31, 29). A successful run makes 424 individual axis steps, inks 219 points and reports no missed motion. The header shows the final position, pins, switches, faults and counters. Each `#` represents an inked point.

The [guest program](../examples/wick/plot.wick) uses five of the seven disk slots. The remaining two hold up to 128 bytes of vector data. Install the program once, then replace only the drawing. For a small design the shell itself can supply the path.

```sh
mise run run -- shell --disk studio.img 'put path M22 LT2 LTT L2T L22 LTT M2T LT2' 'run plot'
```

The square has opposing corners at (2, 2) and (29, 29). Each axis starts at zero on boot, positive to the right and down. All tasks on one boot share the head and sheet. Running the program again in the same session adds ink to the previous drawing. A new boot gives you a blank sheet. Use an initial `M` to choose a starting point.

### Path format

Each instruction has three characters. `Mxy` moves with the pen up. `Lxy` draws to (x, y), including both endpoints. Coordinates are single base-32 digits, with `0` through `9` followed by `A` through `V`. Commands may touch or have spaces, CR or LF between them. The file has no header or terminator. See [sail.path](../examples/sail.path).

The first pass checks every command before making a mark. Exit codes 1, 2 and 3 mean unknown command, incomplete coordinate pair and invalid digit, respectively. A missing file returns 65534. A file larger than the input buffer returns 65532. An empty path succeeds without moving the motors.

The second pass reads the current head position for each segment. It sets the step count to the larger absolute displacement. Each axis starts with half that count, rounded down, in its accumulator. Every pulse adds the axis distance. When the accumulator reaches the count, the program subtracts the count and steps that axis. Both axes can step at once. A zero-length segment sends one command without a step, so `M77L77` draws a dot.

The entire shell session has a 100000-cycle budget. Long zigzags can exhaust it even when the file fits. Shorten the path if the machine stops with status 3. The displayed sheet then shows only completed pulses.

## Watch a driver

```sh
mise run run -- debug-shell --ro studio.img 'feed run plot' 'catch call 25' 'go 50000' 'regs 3' clear 'vcd 640' > stroke.vcd
```

The debugger catches the first [stroke call](kernel.md#plotter-services). Look for a write of 63 to ff93 after validation, followed by three writes to ff90 per command. The first sets direction and pen state with both step pins low. The middle write raises one or both step pins for a move. The third pulls the pins low again. A final zero raises the pen. Check `plot_x`, `plot_y`, `plot_moves` and `plot_marks` against those transitions.

The supervisor serializes each stroke. A task may run between a position query and a stroke or between two strokes. Give a single task control of the plotter when a drawing must stay aligned.

## Drive the pins directly

```sh
mise run run -- paper examples/spiral.ff 5000
mise run run -- debug examples/spiral.ff record 'go 4500' 'last write 0xff90' plotter step plotter
mise run run -- debug examples/spiral.ff 'go 4500' pbm > spiral.pbm
```

[The assembly example](../examples/spiral.ff) walks right, down, left and up. It shortens the leg by two after each pair of turns. The last pin write occurs at cycle 3971. Reverse to that store and the head is still down with `pins=0018`. Step once to lift it. Motion has already ended at (16, 16).

The [device registers](devices.md#plotter) expose the two halves of each row for firmware inspection. Use `paper` inside the debugger for a text view or finish with `pbm` for a plain portable bitmap. The bitmap contains 32 rows of 32 bits. A set bit represents ink. Earlier command reports and the final machine state go to standard error.
