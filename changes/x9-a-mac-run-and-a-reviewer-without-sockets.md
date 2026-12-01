A full run on a Mac and a review in a sandbox that forbids sockets both finish now. On the Mac, a wrapper that mounted the
project by the name a link gave it (`/var/...`, which is `/private/var/...`) was not seen as wider than the work folder;
it is refused now. Three tests bound a socket at a path too long for one and now bind it by its short name from inside its
folder; the tests of the merge job's refusal of two names that differ only by case now build their commits through git's
index, and a case that simulates a disk that folds case holds it (the merge job already read the names from git's own
tree). One test compared a path before and after a link was resolved, and one killed a helper that was already gone; both
say what they mean now. `tests/full.py` prints the first error line of a failure in its leak pass and in a pair. A test
that needs a socket is skipped, with the reason "sockets are not allowed here", where none may be made (one helper in
`tests/helpers.py`, tested on both branches); the demo needs none. The README and CONTRIBUTING give the command and the
measured time of the demo and of the fast set, and what the full set needs.
