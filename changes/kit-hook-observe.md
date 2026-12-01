### Added
- `hook_mode: observe` and `hook_rules`, for how hard the pre-tool hook bites. In observe mode every tool call runs.
  Each call the hook would have blocked is recorded in the run's events (decision allow, `observed: block`), and
  `review-run` flags it as a near miss. Nothing counts, parks or halts, so a team's first run shows the hook's false
  positives without stopping every agent. `hook_rules` sets one rule to `halt`, `block` or `observe` in either mode,
  for example `{"push-main": "halt"}` while observing everything else. `check` refuses other values. An unreadable
  setting leaves the hook enforcing.

### Changed
- A classifier verdict (built-in rules or `classifier_cmd`) now blocks the call and counts toward parking, but no
  longer halts the whole team. It is a model's judgement, and one false positive stopped every agent. Set
  `hook_rules: {"classifier": "halt"}` for the old behaviour. Deterministic security rules still halt.
