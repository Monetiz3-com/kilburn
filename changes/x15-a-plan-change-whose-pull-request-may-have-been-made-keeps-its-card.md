### Fixed
- `factory plan open` made the card and the pull request in two steps. If GitHub made the pull request and the answer
  was lost, and the look for it failed too, the card was closed and the pull request was left open with no card, and the
  next run was refused because a plan pull request was open. The card is now kept when it is not known whether the pull
  request was made, your files are put back as you left them whichever way the run ends, and the next run takes the
  pull request on (when it was made by the kit's own account and holds the same files as your working folder), or makes
  it for the same card when there is none. A card is closed only when it is known that no pull request was made. A pull
  request of another account, or one that holds other files, is never taken on: the run says the plan change waits.
  A card kept this way is only taken on when the kit's own accounts made it.

### Changed
- The part of `plan open` that makes the card, the branch and the pull request moved out of the core into a package
  (`planchange`), so the core is smaller by about forty lines.
