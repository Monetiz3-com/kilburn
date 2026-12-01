### Added
- One way in for work that was not planned. With `sort_cards: true`, a card the queue did not open and nobody gave a
  `kind/<name>` label is sorted once by a new `sorter` role (primary side, one comment `Factory sort: <kind>`), and the kind
  is kept in the card's state: a second verdict changes nothing, and a sorter that names no kind ends at a person.
- The five kinds and their bounds are one table, `flow.KINDS`; a small change keeps a (short) spec, because rules that judge a change come from main's manifest. A change goes to the plan and no builder runs;
  a defect needs a task of kind `fix` (the spec grade already refuses a test that passes before the code exists); an urgent
  card has one attempt, then a person, and a small change has one attempt and is then sorted again as a change; an urgent or
  small task may list only the files its card names (`Paths it may change:`), a small one at most `small_files_max` files and
  nothing risky, or it is sorted again as a change.
- A red main is fixed before any other urgent work and before maintenance: while the main-fix card (`Fixes: main`) is open,
  the others wait and say for which. A wave has at most one maintenance card.
- A landed commit whose trailer says `Reverts: <task>` takes that task out of the landed set (and off the done list); it may
  land again. The wave report shows such a task as reverted.
- The short paths: a small or urgent card's manifest lands on its own, with no spec check, no spec review and no owner's
  approval, when the pull request holds only the manifest and its contract, its paths are exactly the files the card names,
  none is a risky path, and a small change names at most `small_files_max` files (`flow.short_manifest`, asked by the runner
  and the merge job alike; the kind comes from the runner's own state comment on the card). The merge job then gives GitHub's
  one required approval itself. The owner's approval still applies to the build that follows.
- Under `approval_source: records` the card comment and the page's sentence send the owner to the page, never to the pull request.
