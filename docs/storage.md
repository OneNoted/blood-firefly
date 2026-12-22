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

An unused slot contains eight zeros. In the first slot of a file, the first six words hold a name of one to six visible ASCII characters (33 through 126) followed by zero padding. Names are case-sensitive and flat. A slash in a name is a literal character. The next word holds a bank bit at bit 15 and the file's total length of 0–448 words in bits 0–14. The last word is the sum of this sector's payload words modulo 65536. The first sector contains up to 64 words. All payload words after the end must be zero.

Additional slots extend a file. Their first word is 0100 hexadecimal plus the first slot's index (0–6). The next five words are zero. The bank bit and checksum describe the local sector. Its length is the number of words in that sector, 64 except possibly for the last piece. Read the head first and then all its additional slots in ascending slot order, even those before the head. Every file occupies at least one slot. A 130-word file requires three slots with 64, 64 and 2 words. The directory shows a single name with length 130. Unextended files retain their original format.

Slot *i* owns sectors *2 + 2i* and *3 + 2i*. The bank bit chooses the second sector when set. The guest checks that the file's existing slots plus free slots cover the request before issuing a write. Replacing a file writes the other bank of each reused slot and the first bank of newly allocated slots. One write to the older catalog publishes the entire file and releases any surplus slots. A power cut before that write completes leaves the current catalog and its data intact. Deleted and replaced content may remain on unreferenced sectors.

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

## Moving files

```sh
mise run run -- disk new trip.img
mise run run -- disk import trip.img note examples/note.txt
mise run run -- disk dump trip.img note
mise run run -- disk export trip.img note copy.txt
mise run run -- disk export trip.img note words.bin --words
mise run run -- disk import trip.img note words.bin --words --replace
```

Import reads a regular host file. By default each byte, including zero and line endings, becomes one word. The maximum length is 448 bytes on an empty disk. An existing name requires `--replace`. This option also permits replacing an installed program. A new file needs at least one free slot even when empty. Export creates a new host file and rejects any word above 255 in byte mode.

Use `--words` on either command for little-endian pairs, up to 896 bytes. A trailing unpaired byte is an error. `disk dump IMAGE NAME` prints hexadecimal word offsets, eight words per row and an ASCII column. Words outside 32–126 appear as dots. A file can span nonadjacent sectors. The dump follows the guest file order.

The CLI boots a short task and transfers through the same file services as the [line editor](editor.md). Writes follow the usual disk publication rules. The transfer task keeps 448 words free in its own page, so it can fill a whole disk without installing itself.

## Installing a program

```sh
mise run run -- disk new tools.img
mise run run -- disk install tools.img signal examples/os/signal.ff
mise run run -- disk check tools.img
mise run run -- disk dis tools.img signal > extracted.ff
mise run run -- os 500 extracted.ff
```

`disk install` assembles a zero-origin program and boots a short installer task. That task uses the guest put service to store two header words and the program. Word 0 is f1a0 and word 1 is the count of following words. A file can hold 1–446 program words. Include both header words when calculating the number of 64-word slots. A 62-word program uses one slot and a 63-word program uses two. Run `check FILE.wick` to see the requirement for a compiled task. Installing another program under the same name replaces it. The installer refuses an occupied name unless it already contains a well-formed application. Ordinary shell file commands can still remove or overwrite any name.

`disk dis` checks the volume and application header and prints the program as assembly. Reassembling preserves machine words. Program symbols, data boundaries and original source locations are outside the format. Use [verified source maps](debug.md#following-an-installed-program) to recover symbols in the debugger. A valid header identifies the layout only. It makes no promise that executing the words will finish or produce useful output.
