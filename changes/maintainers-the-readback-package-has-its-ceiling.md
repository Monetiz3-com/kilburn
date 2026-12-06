### Changed
- `scripts/readback/` is a package of its own, with a ceiling of 200 lines decided by the maintainers: the builder's
  read-back before a build (its assumptions and the callers it found, checked against main and the code map) lives
  there, and what holds a build stays in the core.
