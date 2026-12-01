### Changed
- `README.md` rewritten from what is built: what the kit is, who it is for, what it needs (two model tools on
  subscriptions, two agent accounts, no hosted runs), what is proven and what is not, how to start, how it works, why
  a result can be trusted, and, as its last section, the single list of what only a real run can show with what the
  first real run must check for each. The earlier README is kept as `docs/history/README-v0.3.md`.
- `CONTRIBUTING.md` states the real size of the core (about 18,000 lines against the 2,000 the first design aimed
  for) and the plan to bring it down; adds the rules one name, one function and test the real path; `SECURITY.md`
  names the newer things in scope; `docs/QUICKSTART.md` has a part for an owner's own project; `docs/HOW_IT_WORKS.md`
  describes the ladder, the waits, the owner's approval and the machine pass; `docs/SETTINGS.md` holds the settings
  table that used to be in the README.
- Test fixtures that look like a path, an address or a key are built in pieces, so the whole tree scans clean.

### Added
- `tests/test_documents.py`: every `factory` command a document shows exists and parses; the size the documents state
  is within ten percent of the real one; the README's first screen says what it is, who for, what it needs and what is
  proven; links resolve; the last section of the README is the only list of what a real run must show; no tracked
  file holds a path, host, address, session id or secret by the kit's own scanner, or names a maintainer or their
  organisations (checked by hash, so the test names nobody).
- `docs/DESIGN.md` says at its top that it is the design record, and its store-and-commands section now says what
  wave 8 removed (the store's command line, the store runner and the Postgres backend); `docs/WHY_IT_WORKS.md` no
  longer describes the claim and lease commands. A test holds that no current document shows a removed command.
