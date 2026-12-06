### Fixed
- When a task waits for a card that was closed without landing, the queue and the page said the card "was closed by
  hand", although nothing there knows that a person did it (the factory marks a card done and closes it itself, and its
  change can still be missing from main). They now say what is known: that the factory closed it as done but its change
  is not on main; or the account GitHub names as having closed it, and whether it is one of the factory's own accounts;
  or that GitHub did not say by whom. The choice to reopen the card or drop it is unchanged.
