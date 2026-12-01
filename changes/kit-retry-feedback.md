### Fixed
- A builder sent back to fix its PR now sees why. Its prompt adds each changes-requested review's text and inline
  comments on the failed head, or each failing check's summary and the last 60 lines of its Actions log, plus failing
  statuses (at most 12,000 characters). Before, it saw only "changes requested" or "checks failed". The card's state
  comment keeps the short note.
