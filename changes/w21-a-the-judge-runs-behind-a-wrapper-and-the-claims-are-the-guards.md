# The isolated judge runs behind a container wrapper, and what it claims is what it does

Behind `FACTORY_GRADE_WRAPPER` (real mode) the judge's folder is made inside the mounted tree under a fresh name after
the change's commands ended, its paths are relative to the tree, and the interpreter is the image's own `python3`;
before this the judge's folder and interpreter were the host's and did not exist inside the container. Without a
wrapper nothing changes. The pytest judge also names `--confcutdir` at its own folder, so a `conftest.py` beside the
unpacked files is not read. A Python acceptance test is refused when a package file, a relative import or a task file
sits in the chain of what it imports, or when it puts a folder on the import path at run time. `doctor` warns about a
writable judge interpreter only when no wrapper is set. A note of an earlier change said that no file of the change
is ever loaded by the runner: the guard is that no file of the change is on the runner's path or named to it, and
what the account the checks run as can write (the interpreter's folders, the judge's own folder) stays open without
a container per check; the threat model says so, mode by mode.
