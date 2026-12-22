# A measurement bench in 2 KiB

The [scope](../examples/wick/scope.wick) and [calibration tool](../examples/wick/settle.wick) are ordinary guest programs. Install both on a fresh volume, leaving one slot for a measurement log.

```sh
mise run run -- disk new bench.img
mise run run -- disk install bench.img scope examples/wick/scope.wick
mise run run -- disk install bench.img settle examples/wick/settle.wick
mise run run -- shell --ro bench.img --signal 128:0,1023 'run scope 16'
mise run run -- shell --disk bench.img 'run settle 732' ls
mise run run -- disk check bench.img
```

## Choose a waveform

`--signal P:L0,L1,...` describes a repeated sequence of 1–32 levels. Each level is a decimal code from 0 to 1023. A segment lasts P machine cycles, from 1 through 65535. Keep the specification within 192 bytes. With no signal the external input stays at zero. A single level is constant.

For a rising segment from 0 to 1023 over four cycles, the first five codes are 0, 256, 512, 767 and 1023. Interpolation also applies to the segment from the last point back to the first. At offset t in a segment from a to b, compute `(a × (P − t) + b × t) / P` rounded to nearest, with ties going up.

The clock starts at boot, including all time spent loading programs. In the debugger, `signal P:L0,L1,...` restarts the source at the next cycle. An in-progress conversion keeps the level it already sampled. Pausing in the debugger or waiting for host input costs no cycles. The `os`, `shell`, `debug-os` and `debug-shell` commands accept `--signal`. A packed RAM image omits all peripheral state.

## Read the scope

`run scope N` requests eight samples of the external input, N cycles apart. Omitting N or passing zero selects 32. The usable range is 4 through 512. Other values produce `exit 1`. The first sample appears at the left. The highest three bits of each measured code select its vertical position. Each column also connects that sample to its predecessor.

```sh
mise run run -- shell --ro bench.img --signal 16:512 'run scope'
mise run run -- shell --ro bench.img --signal 128:0,1023 'run scope 256'
mise run run -- shell --ro bench.img --signal 128:0,1023 'run scope 32'
```

The first line displays a constant halfway level. The second also produces a horizontal line, because the period is exactly one full waveform. The third sees eight different phases. To locate the trigger cycle, break on the driver writing the converter command. The first reported clock value after that write is one greater than the sample's zero-based cycle index.

```sh
mise run run -- debug-shell --ro bench.img --signal 128:0,1023 'feed run scope 16' 'watch write 0xff86' 'go 40000' clear 'go 116' analog
mise run run -- debug-shell --ro bench.img --signal 128:0,1023 'feed run scope 16' 'watch write 0xff86' 'go 40000' clear 'vcd 256' > scope.vcd
```

Compare `external` with `adc_held` and `adc_count`. The converter samples on the trigger cycle. The first word reaches the FIFO after four completed cycles. Reads at ff88 then empty it. The [device map](devices.md#pwm-and-sampling) describes the registers.

## Measure changes of direction

Install [Bands](../examples/wick/bands.wick) beside the scope on another volume. The two programs occupy six slots. Their sampling phases can differ because each boot and program load takes time.

```sh
mise run run -- disk new waves.img
mise run run -- disk install waves.img scope examples/wick/scope.wick
mise run run -- disk install waves.img bands examples/wick/bands.wick
mise run run -- shell --disk waves.img --signal 128:0 'run bands'
mise run run -- disk dump waves.img wave
mise run run -- shell --disk waves.img --signal 128:0,1023 'run bands 32'
mise run run -- disk export waves.img wave samples.bin --words
mise run run -- shell --disk waves.img 'run bands 1'
```

Bands acquires eight external samples, subtracts 512 from each, and performs an in-place Walsh–Hadamard transform. At separations of one, two and four, each pair becomes its sum and difference. The resulting coefficients are reordered by the number of sign changes in the corresponding pattern. The leftmost LED column represents the sum of all centered samples. The next represents the first half minus the second. The last uses alternating signs. These patterns measure changes across a block of eight samples. The column numbers have no direct units of hertz.

Each LED represents up to 512 units of absolute coefficient, rounded up. Zero lights no LEDs. With an input held at zero, only the left column lights, all the way up. The eight signed coefficients are saved in display order after the eight raw unsigned codes. A dump shows the first coefficient as `f000`, or −4096. Interpret an export as eight little-endian unsigned words followed by eight little-endian signed words.

An interval of 0 selects 32 cycles. A value from 4 to 512 selects that many cycles. The special argument 1 skips acquisition and reads `wave` instead. It accepts either eight words from a [host transfer](storage.md#moving-files) or a complete sixteen-word record. It recomputes all coefficients and writes the new record before displaying it. Replay therefore needs writable media. Acquisition errors return 1, missing or incorrectly sized replay data returns 2, and raw codes above 1023 return 3. A failed save returns the guest file error.

## Find an operating point

`run settle N` searches all 65 available PWM duties by binary subdivision. The target N is decimal, from 0 through 1023. The task tries a duty, sleeps for at least 896 cycles and averages eight evenly spaced samples of the filter output. This covers one PWM period. A single sample at a fixed phase would include the local ripple. The guest saves the candidate with the smallest observed absolute error, keeping the first on a tie.

The line `PWM=2E ADC=2E0` means duty 46 out of 64 cycles and a measured average of 736. The best reading can shift by a count or two with different initial phases. The program restores its chosen duty after logging. A new boot resets the circuit.

The file `curve` begins with the requested level, chosen duty and corresponding measurement. Pairs of trial duty and measured level follow in execution order. Inspect the words in hexadecimal or export the whole sequence as [little-endian pairs](storage.md#moving-files).

```sh
mise run run -- disk dump bench.img curve
mise run run -- disk export bench.img curve curve.bin --words
```

An invalid target returns 1. Acquisition failure returns 2. A file error returns its [service code](kernel.md#file-services). On either acquisition or write failure the task requests zero duty. The display, converter and PWM output belong to the whole board. Keep one task in charge of the experiment if the measured feedback must correspond to its own output.
