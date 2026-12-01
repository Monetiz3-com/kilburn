### Fixed
- An approval carries over a clean merge of main (P5). A new head keeps the approvals of an earlier head only when
  each step between them is a merge whose first parent is that head and whose second is on main, git resolves it
  without conflicts to exactly the commit's tree, the PR's own diff against its merge base is byte-identical, and
  CI is green on the new head (the merge job's grade; the runner's checks). A new commit, a rebase, a conflict
  resolution, a hand edit in the merge or a merge that changes the PR's files still needs a fresh approval. The
  merge job and the runner read reviews through the same rule (`sfk/carry.py`).
- The carry trusts nothing the shared checkout says about history: a step's parents, whether a commit is on main
  and the merge base with main come from GitHub, and git runs without replacement refs and re-hashes every object
  the diff reads. A review GitHub reports as dismissed never carries.
- On a protected repository GitHub's own rules (stale-review dismissal, last-push approval, which `setup` keeps)
  still win: P5 saves the factory's own wait only where GitHub keeps the approval. When GitHub refuses to merge a
  head on carried approvals, the merge job marks it (`factory/merge`: "carry refused") and nothing carries to that
  head again, so the card goes back to review for an approval of that head instead of retrying every pass.
