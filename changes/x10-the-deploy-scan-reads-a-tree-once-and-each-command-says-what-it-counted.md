### Fixed
- The deploy scan of a large project was read four to seven times in one set-up (about forty-five seconds each), because each
  step of set-up, and the minute, made the read new. What the scan finds depends only on what the tree holds, so it is read
  once for a tree and kept while the tree is the same: for the origin's branch by its commit, for a checkout by its index
  and the size and time of each file that differs from it, however long a set-up takes and whatever step asks. A new commit,
  an edited file, another approvals folder or another "not read" place is a new read, as before. A person who waits is told
  that the scan is working every ten seconds, not every two.
- The commands say what they counted: the look says its count is the files git lists in the folder (tracked ones, and new
  ones it does not ignore), the look for secrets says how many of the tracked files it read and why the others were not,
  and the proof of the gate says "tracked files".
