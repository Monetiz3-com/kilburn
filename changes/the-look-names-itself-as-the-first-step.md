### Fixed
- The look's line about files it did not read stays short on a very large project (one pass over the list, five names and
  a count, files that are not text said as one group).
- On a project with no settings yet but with old instruction files or tool folders, `doctor`, `status` and `adopt` say
  to run `factory fresh --look` first.
