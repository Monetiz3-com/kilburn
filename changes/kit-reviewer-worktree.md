### Fixed
- Reviewers no longer run in the live checkout the runner works from. Each review of a spec or code PR runs in
  `.factory/work/review-<pr>`, a detached worktree at the PR's head (fetched from `refs/pull/<n>/head` when no
  branch holds it). It is reset and cleaned before every review, so nothing a person or an earlier review left there
  reaches the reviewer, and a reviewer reads and runs the code under review, not main's.
