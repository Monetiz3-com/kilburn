### Fixed
- `factory practice` counted a pull request that a person had merged into some other branch as a landed card, and as a
  change that went past a failing grade. It now counts a merge only when it was made into the project's own main branch
  (the one the `main` setting names).
