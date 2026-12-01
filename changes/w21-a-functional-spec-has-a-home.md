### Added
- A functional specification has a home: `docs/plan/functional/<name>.md`, kept as given. `factory plan ids <file>`
  splits it into units (a list item, or a paragraph, under a heading), gives each a requirement id and one line in the
  Master PRD, and keeps the ids in `<name>.ids.json` beside it, so a second run gives the same ids. A unit whose words
  changed keeps its id and is reported as changed (its Master PRD line changes, so `factory change impact` and the
  plan check's follow-up rule follow it to its tasks, cards and approvals as they follow any changed requirement);
  the same words at a new place keep their id; a unit that is gone is retired and its id is never given again.
  `factory plan check` refuses a document changed since its ids were made. The plan skills tell the planning side to
  use the command and never to number the units by hand.
  The making of ids lives in a package of its own, `scripts/planning/`, with a ceiling of its own; only the plan
  check's guard (the document's hash against the one the ids were made at) is in the core.
