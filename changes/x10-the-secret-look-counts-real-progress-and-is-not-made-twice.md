### Fixed
- The look for secrets in a large project told a person who waited "200 of N files" for minutes: its count moved only when
  the chunk next in order was finished, so one slow file held the count of every chunk that had finished after it. It
  now counts the files of every finished chunk, in whatever order they finished, and says how many seconds the look has
  taken, so that a count that waits is seen to wait.
- A set-up that asked about one numbered line read the whole project again (minutes more on a large one). The look at the
  same files, read the same way, is now the same look for the run: the files are known by the index and by the size and
  time of each one that differs from it, so a changed file, another limit or another way of reading is a new look.
