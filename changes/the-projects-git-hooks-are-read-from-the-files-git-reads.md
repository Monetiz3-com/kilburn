### Fixed
- The call table finds the project's git hooks in the common git folder (also from a linked work tree), the hooks path read from the config files themselves, `.githooks` and `.husky` (whose files need no execute bit), and counts the hooks git runs on a commit, merge, pull, checkout or push.
