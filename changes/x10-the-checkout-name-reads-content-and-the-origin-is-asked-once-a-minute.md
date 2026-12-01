### Fixed
- The name of what a checkout holds (by which a scan is read once) is made of the index and the content of each file that
  differs from it, not its size and time: a file edited to the same size with its time put back is read again. A change
  staged with `git add`, after which the file matches the index, is read again too, and a test holds each.
- Correction to the note on reading a scan once: what the scan finds is kept per tree, but the step before it, which asks
  the origin which branch it has and fetches it, is still remembered for a minute for each careful place (`tree`); that is
  one question to the remote, not a read of the files.
