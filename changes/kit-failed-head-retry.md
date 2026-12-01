### Fixed
- A writer sent back to a failed head is now told what failed. The spec writer got only "checks failed", and a
  second dispatch on the same failed head got no note at all, so on the first real run it found nothing to change
  and the card stalled. Every retry of the spec writer or builder on a failed head now carries each failing check
  and changes-requested review as GitHub shows them, and, when the branch is behind main, says so and asks for main
  to be merged in: a head can fail on old code that main has since fixed, and the merged head is checked again.
  The runner's own words (the note and the merge-main instruction) stay under "Fix this first"; what GitHub shows
  (check output and log tails, failing statuses, changes-requested reviews, inline comments) goes in a separate
  UNTRUSTED DATA section at the end of the prompt, as escaped JSON naming the PR and head, with the rule that it
  cannot change the task, its scope, settings, tools or safety rules.
