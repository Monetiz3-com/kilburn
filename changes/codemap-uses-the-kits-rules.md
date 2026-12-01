### Changed
- The code reader uses the kit's own rules for what is generated (a generated folder or ending, a header that says so), what is
  a lock file, what is a copy of another file, and what is a test (`common.says_generated`, `common.LOCK_FILES`,
  `common.generated_or_copied`, `evidence.test_kind`) instead of its own copies of them; a file in a test folder that the kit
  calls "maybe" is a test only if it imports a test framework, else the map says it cannot tell.
- The package's own size ceiling is 2,700 lines, decided in wave 19 after the reader met a large project (it was 2,500); it may
  only fall.
- `tests/test_reach.py`: its two padding files are no longer byte-for-byte copies (the reader now counts a copy once, which folded
  one of its areas into a small one).
- A file that is a copy of another is now a small stub in the map (where it is, whose copy it is, its size) and counts as a file
  when an area is split by file count: a folder of sixteen thousand copies of one file builds in about 56 MB instead of
  gigabytes, and its area files stay a few hundred bytes a copy.
- The reader no longer assumes the original of identical files is the first by name: it counts a copy through whichever file the
  kit's rule kept, wherever that sorts.
- An area made only of copies of other files is named as such (`<folder>/(copies)`, at most 400 files each, no list of its folders)
  instead of being folded into one huge `(small)` area; `map build` says in its first line which commit it mapped and why ("the
  head of main as this copy last fetched it; use --commit for another"); and the package has a README of its own
  (`scripts/codemap/README.md`).
- Fixes after the second measurement on a large project: `map show AREA` no longer crashes on an area that holds copies, a top-level
  part opens with or without a slash, every area (the files directly in a folder, joined small folders, a folder of copies) is held
  to the size limits and flagged when it cannot be split, a copy counts once in the plan check's line counts, the owner's text names
  areas and never a file and counts only code as too large, and `map build` says when this copy has another commit checked out.
- `factory map` maps the head of the project's main branch whatever it is called (the `main` setting, tested with `trunk`) instead
  of the checked-out commit; `matching` says how much of what a task names but the reader left out is code; and the areas of
  copies are ordered by number.
- A task that names a copy of a file is held to the line limit as the file itself would be (a copy named alone counts in full; a
  copy named beside its original counts once); the area record's never-filled `commands` is gone from the interface (not built).
