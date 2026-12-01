### Added
- A risky task (its manifest names risk labels) must fill three sections of its contract: Who can use it, What could
  go wrong, How it is undone. The task lint, which the grade of a spec pull request runs, refuses a risky spec that
  leaves one missing or empty and names the section. The spec skill lists the same three; the spec check reads them.
- The risky reviewer's finishing rules ask for the security look the review skill describes, and a test fails if the
  reviewer's prompt does not carry it.

### Changed
- The Master PRD's decisions record the fact-forcing guard as not built: the trial it came from showed no effect, so
  nothing makes an agent state the facts before it edits.
- Whether a spec is risky is judged from main, never from the manifest the spec itself writes: the card's risk labels
  (read from the card), the settings' risk paths against the paths the task may change, or the manifest's own labels,
  by the one rule `risk_labels`. A risk-labelled card whose manifest says `"risk": []` still has to fill the sections.
- Limit, stated plainly: the settings' risk paths are matched against the task's declared path patterns with each `*`
  taken as a name, so a broad pattern such as `src/**` does not hit `src/auth/**`. The card's risk label is the guard
  there: the queue puts the wave file's risk labels on the card, and the grade reads them from the card.
