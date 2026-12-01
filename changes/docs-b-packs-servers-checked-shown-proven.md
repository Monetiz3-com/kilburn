### Changed
- `docs/PACKS.md`: a server recipe in a pack is now checked by `factory pack check`, its `start`, `ready` and `stop` are
  shown to the owner in full, and it is proven (started, waited for, stopped) before the change lands, so the page says so
  and no longer tells the owner to open each server file. `tests/test_packs_doc.py` holds this to `teampack.serverpart`.
- `docs/SETTINGS.md`: the `accept_scope` row says documentation runs none of the landed commands only outside the folders
  that run everything (`docs/plan`, `docs/program`, `docs/tasks`, `.github`, `config`, `project`, fixtures, test data,
  snapshots) and that a `requirements.txt` is a build file; the "scheduled full run" wording is now "the full run (at least
  every `full_run_hours`)". The test holds `docs/program/PRD.md` to running everything and `docs/HOW-IT-WORKS.md` to none.
