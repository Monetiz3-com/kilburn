### Added
- `scripts/setupguard/`: set-up that knows it can be killed, run twice and left half done. A set-up or install writes a
  list of the files it writes, as it writes them, and removes it at the end; after a kill, doctor and the next set-up say
  "an earlier set-up did not finish" and set-up offers to take back exactly those files (a file changed since is left
  alone and named). One set-up or install runs in a folder at a time, with a sentence for a lock whose process is gone.
  The records folder is tried for writing before the first call to GitHub.

### Changed
- When set-up stops after it has made something on GitHub (labels, the status issue, a branch, the pull request) it names
  what stays there instead of saying "Nothing was kept", and a run again replaces the branch it made itself, or uses
  the next name when another file is on it; nobody is asked to delete a branch by hand.
- A project's own file where the factory keeps its master requirements document is said before the first question, in the
  same sentence by set-up, the plan check and `plan ids` (`setupguard.guard.master_collision`).
- `docs/COMMANDS.md` no longer says a stopped set-up leaves nothing: it says what is true for a stop, a kill and GitHub.
