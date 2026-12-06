### Fixed
- On a private repository of a free GitHub organisation, GitHub answers the branch-protection calls with a refusal that
  asks for a paid plan or a public repository. `protect --apply` (and every other command that reads or sets
  protection) now says so in plain words: make the repository public or move the organisation to a paid plan, and until
  then the factory merges nothing by itself and nothing on GitHub stops anyone merging or pushing to main without its
  checks. It changes nothing when it gets that answer: no protection is set and nothing is written to main.
