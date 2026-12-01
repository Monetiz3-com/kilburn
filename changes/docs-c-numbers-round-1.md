### Changed
- `tests/test_doc_numbers.py`, review round 1. A number written as a word now counts where it states a default or a
  limit ("five by default", "at most twenty", "after fifteen", "up to three"), and the promised Python version is held
  against `pyproject.toml`. Also held: summary.py's line limit, the adoption record's row limit, `small_files_max`,
  `max_failures` and `max_review_rounds` in prose. Proved by twenty edits, each of which fails.
- HOW-IT-WORKS, FIRST_HOUR and the FAQ: four sentences reworded so their numbers name their setting.
- `docs/FAULTS.md` fault 13: a card a person opened now waits, at its build start, for a live card on overlapping paths
  (builder 5's 7847779), with its tests; a card whose spec has not landed is compared only once it reaches its build.
