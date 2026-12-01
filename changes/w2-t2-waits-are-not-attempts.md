### Added
- A failure that is not the task's fault is a wait, not an attempt. When an agent run fails, its own output is checked
  against `wait_patterns` (usage limit, not signed in, network unreachable, rate limited). A match leaves the attempts
  count alone, puts the card in a named wait with the reason and a retry time (`wait_retry_minutes`), and shows it in
  `status` and on the health page. The card runs again after the retry time. Three waits in a row on one card count as
  one attempt, and the card says so. A wait that lasts longer than `wait_deadline_minutes` sends the card to a person.
