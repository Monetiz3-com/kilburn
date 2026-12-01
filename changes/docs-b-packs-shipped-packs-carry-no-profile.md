### Changed
- `docs/PACKS.md`: the shipped packs carry skills and servers and no profile (the kit already has profiles for sbt, Maven,
  Gradle and the common test runners; a profile of a pack is for a runner the kit does not know). `tests/test_packs_doc.py`
  fails if a shipped pack gains a profile folder before the page says so.
