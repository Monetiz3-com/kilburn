### Fixed
- A card that `plan open` kept (its pull request unknown) was judged to have a recorded pull request when anyone had
  commented the record line on it. The record now counts only when one of the kit's own accounts wrote it, as the
  author check of the pull request does, so a stranger cannot make a kept card look done.
