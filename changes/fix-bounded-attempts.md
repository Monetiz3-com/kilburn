### Fixed
- Attempts are bounded per card: three on the spec side and three on the build side (the new defaults of
  `max_failures` and `max_review_rounds`), counted on every return to the author and never reset by a push, a new
  head or a stage change. Before, a builder pushing a failing change looped for ever. The card then waits for a
  person with one comment, and `factory release-card ISSUE [--more N]` gives it N more attempts (agents cannot run
  it). The rest of the ladder (re-cutting a task, the other model family) and named waits for outside failures such
  as usage limits are later changes.
