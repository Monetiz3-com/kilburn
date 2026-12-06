### Fixed
- `factory handover start` refused every hand-over that had been published on main, which is the way the docs say to
  share one: publishing is itself a commit, so main was always one commit past the commit the file was written at. It now
  asks what changed on main since then. A change only inside the hand-over folder keeps the file current; a change to
  anything else, a stamp main does not come from, or a git that cannot say still refuses, as before. A file moved out of
  the folder (or a plan file moved into it) counts as a change outside it, and the refusal names the first paths that
  changed.
