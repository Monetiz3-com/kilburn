A program the guard does not read could rewrite the work area's `.git` file, and a plain `git commit` then moved the
owner's own branch.

### Changed
- Before any git command of an agent is allowed, the guard compares the work area's `.git` file, and the `commondir` and
  `gitdir` files in its folder of the shared git folder, with the record the launch keeps in the guard's environment; any
  difference, a missing file, a folder or a link in its place is refused and halts the team.
- A `-c` key that names no program, no path and no remote (`user.name`, `user.email`, `gc.auto`) refuses the one call and
  no longer halts; `core.pager` passes only as `cat` or empty, any other value halts.
- `git update-ref --stdin` refuses the one call with "name the ref on the command line" and no longer halts.
