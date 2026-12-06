### Fixed
- A failure that came up on several cards handled in the same pass is counted on each of them: the cards run at
  once, and two of them noting the same failure could each overwrite the other's note, so a cause behind several
  cards could go unseen and no repair card be opened. The notes are now made one at a time.
- The analysis's step at the end of a runner pass (when the analysis is chosen at set-up) no longer ends the runner
  when the code map cannot be read, as for a project whose main is not yet on GitHub: it is said, and the pass goes on.
