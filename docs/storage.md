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
