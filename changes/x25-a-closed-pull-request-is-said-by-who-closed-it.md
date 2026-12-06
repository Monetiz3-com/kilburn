### Fixed
- When a pull request of a card is closed without merging, the card waits for a person and the page said the pull
  request "was closed by hand", which nothing there knows. The runner now records who closed it as GitHub's events
  name them, and the words say so: closed by the factory's own account, closed by someone else (named), or closed with
  nobody named. A card parked before this version keeps the plain words: it was closed.
- A card that sits closed with the done label was said to be closed by the factory. The label can be set by anyone, so
  the words now read who closed it first: the factory's own accounts (builder, reviewer, merger, runner) are named as the
  factory's, anyone else is named, and a closer GitHub did not name is said so. After a reopen the newest closing counts.
