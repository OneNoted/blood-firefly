# Disk images

```sh
mise run run -- disk new field.img
mise run run -- disk check field.img
mise run run -- disk recover field.img second.img
```

A fresh image has seven free slots. Creation and recovery require a new destination name. Checking and recovery read the original without updating it. Use a regular file exactly 2,048 bytes long. Each adjacent byte pair represents one little-endian word. The first 64 words belong to sector zero. See the [sector controller](devices.md#sector-controller) for transfer timing.

## Catalogs and payloads

Sectors 0 and 1 are two generations of the catalog. A new disk starts at generation zero in sector 0 and 65535 in sector 1. Generations advance modulo 65536. The word offsets below are relative to the start of each sector.

| Words | Contents |
| --- | --- |
| 0 | Magic f516 |
| 1 | Generation |
| 2–57 | Seven eight-word entries in slot order |
| 58–62 | Zeros |
| 63 | Additive inverse of the preceding 63 words, modulo 65536 |

An unused slot contains eight zeros. In an occupied slot, the first six words hold a name of one to six visible ASCII characters (33 through 126) followed by zero padding. Names are case-sensitive and flat. A slash in a name is a literal character. The next word holds a bank bit at bit 15 and the file's length of 0–64 words in bits 0–14. The last word is the sum of those data words modulo 65536. All payload words after the end must be zero.

Slot *i* owns sectors *2 + 2i* and *3 + 2i*. The bank bit chooses the second sector when set. Replacing a file writes the other bank first. Switching to it takes one write to the older catalog. A power cut before that write completes leaves the current catalog and its data intact. Deleted and replaced content may remain on unreferenced sectors.

## Inspection and recovery

`disk check` checks the magic and sum on both catalog sectors. It chooses the newer of adjacent generations, reports a single intact header as degraded and refuses ambiguous ordering. It validates every active slot, rejects duplicate names and checks the length, sum and padding of every referenced sector. It never silently substitutes an older revision for a damaged active file.

`disk recover` validates the complete contents of each generation independently. The newest sound generation supplies a fresh image with both catalog headers and only live data. Recovery may therefore discard the last update. A previous catalog can itself describe a sector reused since its publication. If neither generation is intact, recovery fails. The small sums detect many accidental changes but can miss compensating errors.

## Keeping a volume across boots

```sh
mise run run -- disk new log.img
mise run run -- os 10000 --disk log.img examples/os/boots.ff
mise run run -- os 10000 --disk log.img examples/os/boots.ff
mise run run -- os 10000 --ro log.img examples/os/directory.ff
mise run run -- disk check log.img
```

The counter prints `0001` and `0002`. The directory program prints `boots`. The active catalog is now sector 0 at generation 2, and the counter's data lives in sector 3. Use `--ro FILE` for a write-protected disk or `--disk FILE` for a writable disk with `os` and `shell`. Without a path, each boot gets a new temporary volume. The `debug-os` and `debug-shell` commands accept the same options but always discard changes.

The host validates the assembled disk image before boot and again before saving. Only a clean OS shutdown publishes completed writes. A nonzero task exit value is application data. A fault, deadlock, input error, exhausted machine budget or interrupted process leaves previous host contents in place, even if an earlier guest call reported success. Boot RAM images contain no disk contents.

Saving creates a short-lived file named after the image with `.firefly-lock` appended. While holding it, Firefly compares the current host bytes against those read at boot and refuses to overwrite a changed file. Concurrent Firefly saves can therefore fail with an existing lock or a stale image. A process killed during save may leave a lock behind. Check that the volume is idle before removing a stale lock. Use a single writer and avoid editing the file externally during a save. Replacement relies on a same-directory rename and normal host filesystem semantics. Simulated power cuts model the sector device only.

## Installing a program

```sh
mise run run -- disk new tools.img
mise run run -- disk install tools.img signal examples/os/signal.ff
mise run run -- disk check tools.img
mise run run -- disk dis tools.img signal > extracted.ff
mise run run -- os 500 extracted.ff
```

`disk install` assembles a zero-origin program and boots a short installer task. That task uses the guest put service to store two header words and the program. Word 0 is f1a0 and word 1 is the count of following words. A file can hold 1–62 program words. Installing another program under the same name replaces it. The installer refuses an occupied name unless it already contains a well-formed application. Ordinary shell file commands can still remove or overwrite any name.

`disk dis` checks the volume and application header and prints the program as assembly. Reassembling preserves machine words. Names, data boundaries and original source locations are outside the format. A valid header identifies the layout only. It makes no promise that executing the words will finish or produce useful output.
