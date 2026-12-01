The owner's whole-tree secret scan reads lock files and files that only say they are generated: they are left out of
the counts and the map, but a comment line must not hide a secret and a registry token in a lock file is a real leak.
Only byte-for-byte copies and generated folders are skipped, as before.
