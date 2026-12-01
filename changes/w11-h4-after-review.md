### Changed
- A deleted comment of a card's record never buys another attempt. The count used is the larger of the runner's attempt
  comments and its state comment; when the attempt comments say fewer than the state comment (some were deleted), or the
  state comment is gone from a card that already has a branch or pull request and the runner has spoken on, the card
  waits for a person with the reason in words ("part of this card's record was removed"). Choosing to try again starts
  a clean record that keeps the larger count. A state written before the history existed is carried onto it on its
  next write.
- Each attack of build wave 11 is its own test file (`tests/test_attacks_<task>.py`).
- A card whose state comment is gone while its history of attempts is still on it is held for a person too; deleting the
  state comment on every pass no longer gives the one-time runs back. The edit history of the state comment is read a
  page at a time, so a card edited by the runner more than 100 times is not taken for edited by someone else.
- The guard refuses every agent role any delete or edit of a comment, through `gh api` (DELETE, PATCH, or a field sent to
  a comment's path, with or without a query), the GraphQL comment mutations, and `gh issue comment` or `gh pr comment`
  with `--edit-last` or `--delete-last`. Reading and adding comments stay allowed. The refusal comes before a
  reviewer's refusal to read, so it names what it is.
- A card whose stage label says it is past intake but that has no record by the runner (no state comment and no history)
  is held for a person ("this card's record was removed"), not started afresh. The runner now always writes its state
  comment when it moves a card on. What is left: a person with write access who removes every comment of the runner
  and the stage label by hand makes the card look new. That needs a person each time and is not a loop.
