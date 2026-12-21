# The Firefly shell

```sh
mise run run -- shell help 'echo hello from RAM' 'sum 20 21 1' ps time led exit
```

With no command arguments, `mise run run -- shell` opens a live terminal. Type `help` to see the commands and `exit` to finish. You can also pipe a script into standard input. A terminal shows a prompt. A pipe receives only the guest output. Both modes use a 100000-cycle budget.

When the supervisor reads an empty attached port, the machine pauses before the load retires. The CLI flushes output and waits for input. Feeding bytes resumes the same instruction. EOF detaches the port, so the read returns ffff. Time spent typing costs no simulated cycles. The port accepts up to 4,096 bytes per refill.

In the scripted form each argument supplies one command. The CLI joins the arguments with line feeds and sends the bytes to the serial port. A user program in PID 1 reads them through system calls, edits a bounded line, looks up the command in memory and runs it. This works entirely inside the guest. The process terminates at end of input even if the last line has no newline.

| Command | Behavior |
| --- | --- |
| `help` | Print the list of commands |
| `echo TEXT` | Copy the rest of the line and append a newline |
| `sum N ...` | Add unsigned decimal words. Reject invalid digits and overflow in either an operand or the total |
| `ps` | List PID, scheduling state, completed turns and retired user instructions |
| `time` | Print the low 16 bits of the simulated cycle clock |
| `led` | Ask the display driver to scan a lantern |
| `exit` | Stop the service task and exit, ignoring the rest of the input |

The shell accepts 63 printable ASCII characters per line. A tab becomes a space. Backspace and delete remove one character. Carriage returns are ignored. Invalid bytes or an overlong line cause `line rejected` and discard the line, so a valid prefix cannot run accidentally. Unknown commands and invalid arguments print `?`. Input is limited to 4,096 bytes and a script gets 100000 machine cycles including the kernel.

PID 2 handles `ps`, `time` and `led`. It waits for a request from the shell, performs the service, then replies. You can see this relationship in the process listing. The last display capture appears after the terminal transcript. Inspect the guest programs and launch them with an explicit quantum as follows.

```sh
mise run run -- app shell > reader.ff
mise run run -- app tools > service.ff
mise run run -- os 12000 --quantum 16 --input ps reader.ff service.ff
```

The shell uses logical words 432–495 for its line and leaves 16 words at the top of its page for the stack. The service task uses its own page and local stack. Neither can address the other's memory.
