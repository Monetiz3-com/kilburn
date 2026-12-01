### Fixed
- A card parked because a wait ran past its deadline can now be released with `factory release-card`; its next wait
  starts a fresh deadline.
- Only the last 20 lines of an agent's output are read for `wait_patterns`, and a refused connection alone no longer
  counts as a lost network, so a task whose own tests fail that way still uses an attempt.
- `wait_patterns`, `wait_retry_minutes` and `wait_deadline_minutes` are checked when the config loads.
