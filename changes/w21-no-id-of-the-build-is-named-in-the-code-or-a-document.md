### Changed
- The build's own ids for its tasks and findings (FK-, S-, W-, R2-, A- and B- numbers) are no longer named in a
  comment or docstring of the code, its tests or its examples, nor in a published document; the 200 or so that were
  there are taken out (what each said stays in words), and `tests/test_published_words.py` holds it: a planted id in a
  comment, in a docstring or in a document fails it. `docs/program`, `docs/history`, `changes/` and commit subjects
  are the build's own record and keep them.
