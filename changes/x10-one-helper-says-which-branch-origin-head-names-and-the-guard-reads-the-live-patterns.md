### Fixed
- One helper (`common.origin_head`) says which branch `refs/remotes/origin/HEAD` names, and says none when that branch is
  not there (newer git makes the ref on a fetch, and a branch removed afterwards leaves it pointing at nothing). The deploy
  scan and set-up's reading of the default branch (both the name it records as `main` and the name it gives when the
  settings' branch is missing) use it. The check that the remote's answer and the local ref agree is left as it was: a
  ref that names a branch that is not there still disagrees, because an agent can repoint it.
- The test of the patterns given to git reads the two `git config --get-regexp` patterns the code itself uses (named
  constants), not copies, and it flags a lone backslash at the end of a pattern and a backslash inside a bracket.
