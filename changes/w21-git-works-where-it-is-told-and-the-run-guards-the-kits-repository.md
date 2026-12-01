Git started by the kit no longer inherits `GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR` or `GIT_INDEX_FILE` from a caller:
the product's one starter of git and the map reader remove them, and every test process starts without them, so git
works in the folder it is told to work in. The fast set also compares the kit's own repository configuration before
and after the run and refuses a difference (a changed `core.bare`, a remote, a hook path), and says so in its closing
lines.
