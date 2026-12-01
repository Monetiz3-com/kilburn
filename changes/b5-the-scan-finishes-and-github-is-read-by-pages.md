# The secret scan finishes on a large project, and GitHub is read a page at a time

`factory scan` on a folder no longer reads a byte-for-byte copy again (it says how many were left out), nor the generated
folders (`dist`, `coverage`, `snapshots`, `.next`) nor a binary file; it reads a large file a megabyte at a time, prints a
progress line every few seconds and keeps what it found in `.factory/scan-state.json`. Stopped with Ctrl-C it reports what
it had, and `--resume` goes on after the last file read. `--history N` is a separate pass over what the last N commits added,
fifty commits to a read of git, bounded at ten minutes and saying so. The copy detector is one function in the core
(`common.copy_of`) for the adoption record to use too.

A list from GitHub is read a page at a time, each page with its own 120-second limit; a page that times out, or that
GitHub asks the kit to slow down on, is tried again (after waiting, and saying so), and a page that never answers fails the
read instead of giving part of the list. A "still reading" line comes every ten pages. The comments of many pull requests
are one read of the repository's comments instead of one read each (the lessons step), and the sizes of the open pull
requests are one batched read (health and adoption).
