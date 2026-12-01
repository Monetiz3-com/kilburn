The guard refuses a command that runs a file the run itself made or changed (not in the commit the work area was at
when the run began, or different from it): `./file`, an interpreter's first file whatever its spelling (`/bin/sh f`,
`python f`, `node f`), `python -m module` when the module is in the work area, `source`, a shell fed on its input, and
`xargs -a`. A renamed copy of a refused script is such a file. What stays allowed: tracked files as they are, the
project's test command, build tools, and anything git ignores (dependency folders and build products). What an agent
can no longer do: run a script or test file it just wrote by naming the file (its tests run through the project's test
command). The scan of names also reads the text of `.py`, `.js`, `.mjs` and `.rb` scripts, names a make target that needs
a named target, and reads an included make file. Only the file forms are read: a script run through something the guard
does not read stays made harder, not closed.
