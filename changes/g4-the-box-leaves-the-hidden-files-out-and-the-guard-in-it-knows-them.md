In real mode the container's own copy of the project (the clone the box is made from) checked every file out again, so the
old instruction files the work tree hides came back inside the box, and the guard inside the box was given no list of them.
The box's clone now leaves the same files out, by the same rule, and the list the guard reads is mounted into the box read
only. The keys the guard needs (the hidden list, the commit the run began at, the dependency record) are now made with the
rest of the guard's environment, so a launch through the relay carries them as a launch on the host does; before, only the
host's launch set them, and a real-mode run had none. Hiding stays advice to a tool that loads files by their place, and
the history the box carries still holds the files.

The guard's list of hidden files is now honoured or strictly refused, never silently off: when the variable that names the
list is set but the list cannot be read (missing, a folder, empty, owner-only for the box's user, an empty variable), every
git command that could bring hidden text back is refused (history reads, checkout and restore, the commands that edit the
hiding); with no variable at all nothing is hidden and nothing changes. The list is written readable by the box's user.
Three more ways git has to bring a file back are refused (`checkout-index`, `unpack-file`, `fast-export`), and so is a git
command given a word built by a substitution or backticks while files are hidden (a `commit` message is let through).

While files are hidden, the command inside every `$(...)`, backtick, `<(...)` and `>(...)` of a command line is judged by
the guard as a command typed alone, so a commit message, an `echo` or a `cat` that reads a hidden file through a
substitution is refused (a plain or heredoc commit message still runs). `--ignore-skip-worktree-bits` is barred for
checkout and restore, a variable among the words of `checkout`, `restore`, `diff`, `log` and `show` is refused,
`diff-index` and `diff-files` join the history rules, and an unreadable list is answered with a sentence that says the
list cannot be read.

While files are hidden, a git command whose subcommand the shell builds (`git ${X:-show} ...`, `git $S ...`) is refused, and so
is a line that runs git while it defines a function or an alias, sets the words with `set --`, or expands an array or
`$@`: each lets the shell build the command that brings hidden text back. Known over-blocks while files are hidden: such a
line is refused whatever it then runs. The module page states the limits: a program that runs git itself and the history
the box carries.
