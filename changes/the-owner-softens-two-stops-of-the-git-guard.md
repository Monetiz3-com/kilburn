The owner's decision of 29 November 2026 softens two stops of the guard: a read of a git setting no longer halts the team,
and a harmless habit command refuses that one call and no longer halts it.

### Changed
- `git config --get core.hooksPath` (and `--get-all`, `--get-regexp`, `--list`, `--global --get`) runs and halts nothing;
  a write of the setting halts as before.
- `git stash` in any form, creating a branch or a tag (`checkout -b`, `switch -c`, `branch NAME`, `tag NAME`),
  `git gc` without `--prune`, `git fetch --prune`, `git config user.name` or `user.email` and a git command the guard
  does not know are refused for that one call, with the way out, and halt nothing.
- Still a halt: moving or deleting a branch that is not the task's own, deleting a tag, a write of a setting that names a
  program, a path or a remote, `remote add`, `set-url`, `replace`, `reflog expire`, `gc --prune`, `worktree remove`, a
  push to a remote that is not origin.
