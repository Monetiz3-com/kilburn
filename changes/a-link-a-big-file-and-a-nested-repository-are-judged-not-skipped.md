A committed link to a file of the project is read through its target and named under its own path, and the guard
compares a file as typed and as it really is, so `./link.sh` of a named script is refused. A path the look did not read
(a link out of the project, a pipe, a file of 400,000 bytes or more, a name with a line break) is listed, said by
doctor, and refused by name; so is a script inside a nested repository (a submodule or a clone), which is counted and
said. When the file list comes from git, the folders `tests`, `docs`, `build` and `dist` are read like any other (a
tracked `tests/smoke_deploy.sh` that holds a verb is named); git's own ignore rules keep generated files out. The sentence
for a look that did not finish says which bound stopped it (files, bytes or seconds) with the cure that fits.
