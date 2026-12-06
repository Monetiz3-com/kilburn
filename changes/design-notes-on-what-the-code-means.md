### Added
- A design for 0.9.4's notes on what the code means (`docs/program/DESIGN-0.9.4-code-notes.md`), following published
  work on repository-level code understanding: notes written bottom-up in dependency order, each step a fixed size so
  that any project fits, a queue on disk that resumes after any stop, refreshed after each landing only where the code
  changed, every cited name checked against the code map and a sample checked by the other model family, a running
  coverage count on the status page, and a measurement with and without the notes before they are on by default.
