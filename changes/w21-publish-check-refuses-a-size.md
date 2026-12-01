### Changed
- `factory publish-check` now refuses a snapshot in which a text file (`.md`, `.txt`, `.json`) gives a size in
  millions (the word, a figure that ends in a capital M, or a number written with commas to seven digits or more) in the same
  paragraph as the words for a private project, and says the words to use instead ("a large
  private project"). `docs/PUBLISHING.md` step 3 holds a command that makes the exact replacement in the two change notes already on
  main that still give the size (a note on main is not edited on a working branch, so the release change edits them),
  and says plainly what the check does not catch; `tests/test_published_words.py` runs that very command on copies of
  the notes and requires that each changes and no size remains.
