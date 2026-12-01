### Changed
- `docs/PACKS.md` now says what the pack code does at this commit: the six parts including `closed.json`, the limits the
  reader keeps (`scripts/teampack/reader.py`), the sizes of a skill, a convention and a glossary, and a table of which
  parts are checked and proven. A server recipe, a test-runner profile and a closed path are read and shown to the owner
  but not yet checked (no owner is registered for them, and nothing reads `closed.json`), and the page says so. The
  worked example is now files that read clean. `tests/test_packs_doc.py` holds the parts, limits, commands, shipped packs
  and the example to the code, and fails on the day a part gains its owner so the page is corrected with it.
