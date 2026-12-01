### Fixed
- A test no longer takes a program that needs Java to be installed because the program is there. A Mac has `/usr/bin/java`
  with no runtime behind it (it prints a message and exits 1), so the helper that decides what a machine has now asks
  `java -version`, for at most twenty seconds, for `java`, `javac`, `mvn`, `gradle`, `sbt`, `kotlinc` and `scala`; a case
  that needs one is skipped with "is not installed here" where Java does not run.
- One test keeps the landing and the approval press (a press from the cloud store) under a project folder and a temporary
  folder each about 130 bytes long, and holds that the relay's socket folder still fits a Unix socket path (it falls back to
  `/tmp`) and, where nothing fits, that the kit says in one sentence to set `TMPDIR` to a short folder.
- The test of the look at a project's files counted the calls on every folder above the project too, so a project in a deep
  folder went past its budget of calls; it counts the calls inside the project, which is the number of files it reads.
