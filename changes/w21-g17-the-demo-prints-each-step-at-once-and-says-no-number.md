`factory demo` now flushes each line as it prints it, so with its output on a pipe or in a file the steps show as they
finish and the command does not look hung. Its first line says it takes a few minutes and gives no number. The
project's stand-in formatter in the walks no longer needs GNU `sed -i` (it failed on a laptop's `sed` and so said the
formatter had not handled `config.json` about twenty times), and the kit says that a formatter did not handle a file,
or left it unreadable, once for that file in a run instead of at every write of it.
