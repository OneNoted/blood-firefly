# The Firefly shell

```sh
mise run run -- shell help 'echo hello from RAM' 'sum 20 21 1' ps time led exit
```

With no command arguments, `mise run run -- shell` opens a live terminal. Type `help` to see the commands and `exit` to finish. You can also pipe a script into standard input. A terminal shows `firefly>` while PID 1 waits for input. When a child reads the port, the prompt shows its PID, for example `pid 3>` in the [line editor](editor.md). A pipe receives only the guest output. Both modes use a 100000-cycle budget.

When the supervisor reads an empty attached port, the machine pauses before the load retires. The CLI flushes output and waits for input. Feeding bytes resumes the same instruction. EOF detaches the port, so the read returns ffff. Time spent typing costs no simulated cycles. The port accepts up to 4,096 bytes per refill.

In the scripted form each argument supplies one line. An application that reads the serial port can consume subsequent lines. The CLI joins the arguments with line feeds and sends the bytes to the serial port. A user program in PID 1 reads them through system calls, edits a bounded line, looks up the command in memory and runs it. This works entirely inside the guest. The process terminates at end of input even if the last line has no newline.

| Command | Behavior |
| --- | --- |
| `help` | Print the list of commands |
| `echo TEXT` | Copy the rest of the line and append a newline |
| `sum N ...` | Add unsigned decimal words. Reject invalid digits and overflow in either an operand or the total |
| `ps` | List PID, scheduling state, completed turns and retired user instructions |
| `time` | Print the low 16 bits of the simulated cycle clock |
| `led` | Ask the display driver to scan a lantern |
| `ls` | List each name and length in words, in slot order |
| `put NAME [TEXT]` | Replace a file with the remaining text, or create an empty file without text |
| `cat NAME` | Transmit each word's low byte and append a newline |
| `rm NAME` | Remove the file |
| `run NAME [N]` | Pass the optional unsigned decimal word N to an installed program and wait for its result |
| `exit` | Stop the service task and exit, ignoring the rest of the input |

The shell accepts 63 printable ASCII characters per line. A tab becomes a space. Backspace and delete remove one character. Carriage returns are ignored. Invalid bytes or an overlong line cause `line rejected` and discard the line, so a valid prefix cannot run accidentally. Unknown commands and invalid arguments print `?`. Input is limited to 4,096 bytes and a script gets 100000 machine cycles including the kernel.

PID 2 handles `ps`, `time`, `led` and file commands. It waits for a request from the shell, performs the service, then replies. You can see this relationship in the process listing. The last display capture appears after the terminal transcript. Inspect the guest programs and launch them with an explicit quantum as follows.

```sh
mise run run -- app shell > reader.ff
mise run run -- app tools > service.ff
mise run run -- os 12000 --quantum 16 --input ps reader.ff service.ff
```

The shell uses logical words 432–495 for its line and leaves 16 words at the top of its page for the stack. The service task uses words 432–495 for command arguments and file data, with a private stack above that. Neither can address the other's memory.

## Working with files

```sh
mise run run -- disk new notes.img
mise run run -- shell --disk notes.img 'put note first light' 'put count 42' ls
mise run run -- shell --ro notes.img 'cat note' 'rm count'
mise run run -- shell --disk notes.img 'rm count' ls
```

The first session lists `note 11` and `count 2`. The second prints `first light` followed by `read only`. The third removes `count`. Without a path, any files last for the current session only. [Disk images](storage.md) describes writeback and recovery.

Names have one to six visible ASCII characters with no spaces. The first space after a name in `put` separates the text. Additional spaces become part of the file. The line limit applies to the whole command. A one-letter name leaves 57 characters for the text. A task using [file calls](kernel.md#file-services) can store up to 448 words. The worker has room for 64 words and prints `short` if `cat` would exceed its buffer.

A request starts with a command number. For `put`, `cat`, `rm` and `run`, PID 1 then sends the arguments one character per message through the same bounded mailbox and ends with a zero word. The service task splits the name from its text, issues a file call and replies after it has printed any result. Errors appear as `?`, `missing`, `full`, `read only` or `damaged`. An empty listing prints no rows.

## Launching applications

```sh
mise run run -- disk new apps.img
mise run run -- disk install apps.img meter examples/os/signal.ff
mise run run -- disk install apps.img duet examples/os/duet.ff
mise run run -- disk install apps.img bounds examples/os/bounds.ff
mise run run -- shell --ro apps.img 'run meter' 'run bounds' 'run duet' ps
```

The display program prints `ready` and scans a bitmap. The bounds test attempts to store beyond its private page, so the shell reports `fault 5`. The duet starts another child in the fourth window and prints `=*`. After the parent collects the children, `ps` shows the two original shell tasks.

The worker asks the [kernel](kernel.md#starting-and-joining-tasks) to load an [application](storage.md#installing-a-program) into a child window and then joins it. Use one space between the name and the optional argument. The argument defaults to zero. Values outside 0–65535 and non-digits produce `?`. A nonzero exit word prints as `exit N`. Missing files, data files and occupied windows report `missing`, `not code` and `full`. A program that never finishes can exhaust the session budget or deadlock it.

Programs share the mounted files, terminal queues and display with the shell. In particular a program reading serial input can consume subsequent lines of a script. Only execute applications whose behavior you intend. Use a read-only mount to keep applications from changing the disk. If a child writes data and then faults, the shell can collect the fault and still save those completed writes on clean shutdown.
