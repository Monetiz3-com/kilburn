### Fixed
- A card was marked done when its pull request had been merged, into any branch. A pull request that a person merges
  into a branch other than the project's main branch (the `main` setting) no longer closes its card, in either merge mode:
  the card waits, for a person, and the note says "PR #n was merged into X, not Y" and what to do (open a pull request of
  the change into Y). The same holds for a plan change, a spec and a re-cut. When GitHub gives no branch for a merged
  pull request the card waits and says so; it is never done on a guess. The runner, the page, the health reading, the
  roster and the plan card all read the same answer. The wave report says, on the row of such a card, where it was merged,
  and `factory practice` counts a landing only into the project's own main. A card that was marked done before this
  version is not looked at again.

### Changed
- `pick_pr` (the reading of a card's pull request) moved from the core to `planning/landing.py`, line for line the same
  but for the branch it keeps.
