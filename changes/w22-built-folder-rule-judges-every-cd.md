The rule for a folder chosen when the command runs now judges every `cd` and `pushd` of a command by itself: the exact
idioms `$(pwd)` and `$(git rev-parse --show-toplevel)` run, and a later `cd $X` or `cd ${X:-/root}` in the same command
is still refused. `env -C` and `--chdir` read a built target as `make -C` does, an empty `CDPATH` and `unset CDPATH` run,
and the sentence names the folders that do run.
