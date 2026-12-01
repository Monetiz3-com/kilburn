The guard's look at a project's scripts is several times faster on a very large project. It no longer asks the file system
about every path git lists (it asks only about the script, make, just, task and package files it reads), it finds submodules
and nested clones from git's own list instead of testing each path, and it reads a package file's `scripts` (a large
workspace's dependency lists were most of that text, and were wrongly taken for scripts). On a synthetic workspace of 60,000
tracked files with 600 package files and 600 makefiles the look took about 0.6 seconds before and about 0.16 after, on a warm
cache, against its limit of 10 seconds; a slow test builds that shape and holds the look to a third of the limit, and fast tests
hold the number of file system calls and the reading of a package file. A submodule that is only a recorded commit (no
folder yet) is now named as nested. The sentence when the limit is still passed says that `npm test` and `make` targets are
not run by name until the owner raises `look_seconds` or puts generated folders in the ignore file.
