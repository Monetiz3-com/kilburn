### Changed
- `docs/PACKS.md` no longer says nothing in a pack can turn a check off: a pack profile is merged over the kit's profile
  of the same name and fills every gate setting the project's settings do not set, so it can change the command that runs
  the tests, how a run is read and which files count as acceptance tests, and the page says to read a profile change as a
  change to the gate. `tests/test_packs_doc.py` imports the glossary from `teampack` (it moved) and holds that merge.
