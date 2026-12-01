### Added
- The guard holds one principle for an agent's git commands in its work area, which shares its git folder with the
  owner's checkout: they read anything not hidden and write only the work area's files and index, commits on the task
  branch and that branch on the remote; every other write into the shared folder is refused, in the owner's words and
  with the honest way where there is one. A new package module, `scripts/freshstart/gitshared.py`, only reads: it
  returns facts about what a command would write, and the core holds the one rule that refuses any fact that is not
  the task's own branch or a push to origin; a git command it cannot read is refused.

### Changed
- Refused now, though they passed before (every refusal that was there stays; these are added): `switch`/`checkout` with `-c`, `-C`, `-b`, `-B` or `--orphan` for another
  name, and `switch`/`checkout` of another local branch (the next commit would move the owner's branch); `branch NAME`,
  `branch -c/-C`, `branch -u`, `--unset-upstream` and `--edit-description` on another branch; `tag NAME`; every
  `update-ref` form except the task's own branch (and `--stdin`); a fetch or pull refspec with a destination, and
  `fetch --prune`, `-p`, `-P`, `--refmap`, `--set-upstream`; every `git stash` form (commit the work on the task
  branch instead); every write of git settings in any form, including `include.path`, `pager.*`, `gpg.program`; `-c`
  settings other than a short list of display and merge settings; `replace`, `notes` writes, `remote prune`,
  `remote update --prune`, `submodule` writes, `pack-refs`, `gc`, `repack`, `maintenance`, `lfs install`,
  `filter-branch`, `filter-repo`, `fast-import`, `rerere`, `bundle` that makes or opens one, `rebase` of another
  branch or with `--exec` or `--update-refs`, `bisect run` (and `bisect` on a git older than 2.43), a push to a remote other than origin, and a git command the
  guard does not know.
