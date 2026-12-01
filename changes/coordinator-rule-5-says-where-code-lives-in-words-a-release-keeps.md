### Fixed
- `CONTRIBUTING.md` rule 5 says again where each kind of code lives (the command line, planning, prompting, reporting,
  the maintainers' tools, the map's questions, set-up and a team's packs), now in the rule's prose. The fourth release
  had dropped these sentences, because they sat inside the ceiling lines that `factory ceilings --write` rewrites.
- `tests/test_ceilings.py`: a release commit may change nothing in `CONTRIBUTING.md` but the ceiling lines, and
  `tests/test_ceilings_freeze.py` holds that a sentence above the lines survives `--write`.
