### Changed
- `docs/HOW-IT-WORKS.md`: the cut-over's first two steps wait until a project's own timed merge workflow is gone from
  main (one only switched off in GitHub's settings does not count).
- `docs/REAL-RUN.md` items 42 and 45 say what tests now show (set-up finds a timed merge workflow and the cut-over
  waits for it; a known formatter gets only its kinds of file, and an unreadable JSON file is put back) and keep only
  what a real run must show.
