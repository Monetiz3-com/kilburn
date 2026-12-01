### Fixed
- Adoption reads a state a status file writes in bold, in italics or with a tick or an emoji before the word
  ("T4: **done**", "| T4 | ✅ done |"), so two documents that disagree only in such marks are still reported; and a
  failing install step is recognised by the step itself (`release.run_at` says which step ended it), not by how its
  command line was built.
