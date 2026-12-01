### Changed
- `docs/PACKS.md` no longer says when a pack's server is proven or in which place: that is not settled in the code yet (a
  proof that runs outside the wrapper a task's tests run in is a gap sent back to its builder), so the page says so and
  tells the owner to read every start command before approving. `tests/test_packs_doc.py` fails if the page claims a time or
  a place again before the code settles it.
