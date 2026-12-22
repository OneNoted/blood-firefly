# Editing a file in guest RAM

[Edit](../examples/wick/edit.wick) is a small line editor. Install it once, then start a shell.

```sh
mise run run -- disk new log.img
mise run run -- disk install log.img edit examples/wick/edit.wick
mise run run -- shell --disk log.img
```

At `firefly>` type `run edit`. At `pid 3>` type a file name, for example `log`. Use one through six visible ASCII characters with no spaces. A missing file opens as an empty document. Type `+At anchor`, `+Fog`, `t`, `n`, `+Low tide`, `p` and `x` on separate lines. The inserted line should appear between the first two. The shell resumes after `x`. Use `exit` to finish the session and publish the disk image.

## Commands

| Line | Effect |
| --- | --- |
| `+TEXT` | Insert the bytes following the plus and a line feed. A bare plus inserts an empty line |
| `t` | Move to the beginning |
| `n` | Move past one line, stopping at the end of the document |
| `-` | Delete the next line, if present |
| `p` | Print the document and move to its end |
| `x` | Save the whole document and exit |
| `q` | Discard the edits and exit |

The cursor starts at the end. Use `t` after `p` to return to the first line. An empty command does nothing. End of input without `x` discards the changes. Line feeds separate lines. If an imported file lacks a final line feed, appending adds bytes directly to its last line. The terminal escapes control bytes other than line feed.

Try the same operations as a single script, then [export](storage.md#moving-files) the result. The final `x` may end with EOF. The name and every insertion need a line terminator.

```sh
mise run run -- shell --disk log.img 'run edit' diary '+At anchor' '+Fog' t n '+Low tide' p x
mise run run -- disk export log.img diary diary.txt
```

## How it fits

The program stores a prefix in `text[0..left)` and a suffix in `text[right..128)`. Between them is the free space. Insertion grows the prefix, deletion shrinks the suffix, and motion copies only the bytes the cursor passes. Printing and saving move the entire suffix to the left. The file service receives one contiguous buffer. A six-character name and its zero terminator live in a second buffer.

The installed editor uses five of seven disk slots. One document can fill both remaining slots with 128 bytes, or you can keep two documents of up to 64 bytes each. A full buffer returns exit code 2 and a bad command returns 3. An invalid name can return 1 or the kernel's 65535. Non-byte words return 4. A file larger than the buffer returns 65532. Other [file errors](kernel.md#file-services) pass through unchanged.

Errors close the editor. Afterward the shell consumes any remaining lines, so check the prompt before entering more commands. As with other sessions, the shell has a total budget of 100000 cycles. Save, exit and restart for longer sessions. A failed boot or exhausted budget leaves the original host image in place.
