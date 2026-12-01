### Changed
- The README and `docs/FIRST_HOUR.md` say the computer needs `openssl`: it signs and checks the owner's approvals and
  the demo needs it; without it the demo stops, `factory doctor` says so when a signing key is set, no signed approval
  is believed, and the signing tests are skipped with that reason.

### Added
- `tests/test_documents.py`: what the README and the first-hour guide say the computer needs includes `openssl`.
