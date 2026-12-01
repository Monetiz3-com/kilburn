# A git revision built with `$(...)` or a variable still passes the guard

`git log -1 $(git rev-parse HEAD)`, `git show $(git rev-parse HEAD)` and `git diff $base` are ordinary work and are not
judged as reads of a named file. The test now holds them with the other commands that must pass.
