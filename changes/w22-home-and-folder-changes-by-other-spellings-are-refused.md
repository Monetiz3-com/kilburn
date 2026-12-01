The guard now refuses more ways to give a child shell another home or folder: `export -n HOME`, `declare +x HOME`,
`typeset +x HOME`, `read HOME`, a `HOME` value or an `env -u` name chosen when the command runs, and a `CDPATH`. The
options that change folder (`env -C`, `make -C`, `git -C`, `tar -C`, `--chdir`, `--directory`) are judged as a read of the
folder, and `ln -s` as a read of its target. `cd "$(pwd)"`, `cd $(pwd)` and `cd "$(git rev-parse --show-toplevel)"` run
by their exact text; any other folder chosen when the command runs is refused with the way out. A link in the work area to
a credential is read by what it is. The page says that in practice mode the guard is a net for honest mistakes, and that
only the container holds an agent that is set on it.
