### Fixed
- A runner setup error is no longer counted as an agent failure. When the runner cannot even start the agent (for
  example its worktree cannot be made), it undoes the decision's count and notes that the agent never ran.
  Before, one such error added two failures and sent the card to a person.
- A failed retry counts once. A retry sent for failed checks is counted when it is sent, and its non-zero exit no
  longer adds a second count. Before, one bad retry could take a card from one failure straight to a person.
  Both were found by the first end-to-end run on a real project.
