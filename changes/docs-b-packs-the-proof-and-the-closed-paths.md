### Changed
- `docs/PACKS.md`: the page says a pack's servers are started, waited for and stopped after the owner approves, at the
  landing step, and a change whose server does not come up does not land (the card says it did not pass its proof); the
  closed paths are taken by the merge job's guard and by the plan check, in the present tense. `tests/test_packs_doc.py`
  holds the order in the merge job (approvals read again, then the proof, then the merge) and the closed-path callers.
