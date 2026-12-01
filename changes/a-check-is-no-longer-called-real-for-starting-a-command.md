### Changed
- Adoption no longer calls a check "real" when all its command does is start: a command that prints, lists or exits asserts nothing, a command ending in `|| echo ...` or `; true` is pinned open, and the rest is "runs something". An old stored `real` still loads. The page names a check that asserts nothing.
