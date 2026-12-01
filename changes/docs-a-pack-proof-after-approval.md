### Changed
- `THREAT_MODEL.md`'s server bullet follows the pack proof back to the landing step: nothing a pack brings runs before
  the owner approves it (the grade checks the form only and the page shows every command, not yet run), and an approved
  recipe's server, at its proof and around a gate, runs on the checks machine outside the tests' container, with the
  machine's network, as the user that holds the merge token, in a clean environment; a recipe that does not come up
  does not land and the approval is spent.
- A recipe whose proof fails does not land and is tried again on the same approval when main moves (the approval is not spent); a new commit needs a new approval.
- The pull request of a pack whose proof fails is told which server did not start and its last output (mergejob's comment, servers.NotStarted).
