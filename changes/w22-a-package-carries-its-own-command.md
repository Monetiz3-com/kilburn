### Changed
- A package that owns a command carries it in its own `command.py` (`add(sub)` for the parser entry, `run(...)` for
  what it does), and the command line only names the package in `PACKAGES` and asks it. The `map` command moves out to
  `scripts/mapquery/command.py` and the `inbox` command is carried by `scripts/inbox/command.py`; the command line holds 497 lines under its 500, with the inbox's seven lines out of it. A named package
  that cannot be imported stops the kit; one that takes the name of a command that exists is refused; who may run a
  command (the owner-only list and the refusal inside an agent) and the main-branch check stay in the core and run
  before a package's command is reached. A command that a package carries is listed after the others by `--help`.
