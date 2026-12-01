### Fixed
- A Mac's `/tmp` and `/var` are links: the full set now also runs the fast set with every temporary folder reached
  through a link (`tests/fast.py --linked-tmp`), and the one test that compared git's real path with the linked one
  compares real paths.
- `factory doctor` says git older than 2.31 is a problem, naming what needs it (a judge's snapshot of main, an agent's
  start, the code map): `rev-parse --path-format` fails there, and a Mac with the Command Line Tools of macOS 11 has 2.30.
- `factory doctor` notes, on a Mac whose container runtime is Docker, that the kit is not verified on Docker Desktop:
  an agent may not reach the relay's socket there, and says to check it before real work (Podman, Colima and OrbStack
  run containers in a virtual machine too and are not verified either).
- Tests: the scan for forms only GNU tools read also reads the scripts the walks write; the tests no longer name
  `/bin/true` (a Mac has none); a Mac without `/proc` is held for `alive`; the case-sensitive path rules are held as a
  known expected failure.
- Tests: the passes that hold the most files at once (agents side by side, servers, git steps) pass with only 256 files allowed open, as on a Mac's terminal; the whole fast set did too.
- Tests: the two that started a process with `setsid` (a Mac has no such command) start it with Python, the wait for what it leaves is under a limit, and the scan for forms only GNU tools read now reads every string a test holds.
