### Added
- `factory setup` asks all nine set-up questions, each with a default: new or existing project, the accounts (at
  least a builder and a different reviewer), the model families, builders at once, where tests, merging and deploys
  run (this computer or the owner's cloud machine), outside services (each with what it is for, its environment and
  the NAME of its secret, never the value), the staging, verify and production commands, extra risky paths on top of
  a seed list, and the limits (attempts, review rounds, wave size, lessons file lines). Every answer is written to
  `.factory/config.json`; an existing project starts with `adoption: observe`.
- Set-up also writes the plan templates and an empty lessons file when they are missing (it never overwrites a file),
  and the owner section of the README between markers (text outside them is never touched). Run again with the same
  answers it says "nothing to change" and writes nothing; with a changed answer it shows only what changes.

### Changed
- New default settings `checks_on` (`computer`) and `lessons_max_lines` (`100`).
