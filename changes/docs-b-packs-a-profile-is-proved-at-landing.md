### Changed
- `docs/PACKS.md`: a pack profile is said the same way in both places: checked by `factory pack check`, and proved only at
  the landing step, after the owner approves (it must read its own recorded output right); the page no longer says nothing
  proves it. `tests/test_packs_doc.py` holds that both places agree and that the profiles owner has a proof.
