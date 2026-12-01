### Added
- The owner's choices on a parked card (drop, a simpler version, more effort, try again) are records the page's button
  writes. Each machine pass copies new records in, reads them with the one reader and writes each valid choice to its
  card once, as a comment by the machine's account; the runner's next step reads that comment (only from the machine's
  account) and releases the card through the one function that does it. No terminal command is needed anywhere in the
  owner's path, and a crash between the comment and the ledger writes the comment once.
- A record the reader refuses (not an owner, a card whose park has changed, two different answers, an item no longer
  waiting) is listed on the page with its reason; nothing is dropped silently.
### Changed
- A parked card's page version is always its park (its state), never the pull request's head, so a second press after
  a later park is a new decision.
- One function opens the owner's record store and the machine's ledger (`approvals.open_store`); a relative
  `approval_store` is under the project whatever folder the machine started in, for approve, hold, promote and the choices.
