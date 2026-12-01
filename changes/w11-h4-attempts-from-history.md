### Changed
- Attempts are counted from history, before the run. The runner posts one `Factory attempt:` comment, as its own
  account, before it starts an agent, and one `Factory count:` comment for each other change of a counter (a failed
  round, a review round, more effort from a person). The counters of a card are the sum of those comments; the number
  in the state comment is only read as a floor, so editing it to zero changes nothing, and a run killed after it
  started still counts. A run that worked, or that waited, voids its own attempt comment.
- A one-time run (the other model family's try, the planning side's last look) is written down before it starts.
- A state comment edited by any account but the runner's is refused: the card waits for a person, with the account named
  in words. Choosing to try again starts a clean state comment and keeps the attempts counted from the history.
