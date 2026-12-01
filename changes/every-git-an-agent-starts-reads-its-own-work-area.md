A program that rewrote the work area's `.git` file, ran `git commit` in a child and put the file back moved the owner's
own branch and left no trace.

### Changed
- The launch sets `GIT_DIR`, `GIT_COMMON_DIR` and `GIT_WORK_TREE` for every agent in a linked work area, to the work area's
  own folder in the shared git folder, the shared folder and the work tree: git takes them before it reads the `.git`
  file, so any git an agent's program starts reads its own work area. A box's clone has a git folder of its own and does
  not get them.
- The remaining limit is one program that clears the variables for its child; it is on the design page.
