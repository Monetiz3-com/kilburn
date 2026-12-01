### Changed
- `docs/PUBLISHING.md`: a step "Fill in the public address" between making the snapshot and checking it: make the
  empty public repository first, fill the README's placeholder with its address in every tracked file, and amend the
  one commit; the check's list now names the placeholder and a tracked file under `.factory/` or the agent tool's
  local settings file. Run once on a scratch snapshot: refused before, no placeholder left after, one commit kept.
