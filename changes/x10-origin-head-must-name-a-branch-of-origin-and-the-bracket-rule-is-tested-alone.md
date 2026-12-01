### Fixed
- The helper that says which branch `refs/remotes/origin/HEAD` names answers only when the ref points inside
  `refs/remotes/origin/`; a ref pointed at a local branch (`refs/heads/main`) is no answer, so set-up never writes
  `refs/heads/main` as the name of the branch.
- The test of the patterns given to git has two bad cases whose bracket holds only an escape that is allowed outside one
  (`[a\.b]`, `[x\]]`), so the rule against a backslash inside a bracket is the only one that can flag them.
