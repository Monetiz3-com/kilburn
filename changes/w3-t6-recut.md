### Added
- Re-cut. When the build side runs out of attempts, the planning side now re-cuts the task once, before the other
  model family tries. The `recut` role (primary model, builder account) reads the card, the spec and the evidence of
  the failed attempts, and either narrows the task or posts one comment starting `RECUT: right as written - <why>`.
  A narrowed task is a pull request on `task/<n>.r` that goes through the spec stage and is checked by the other
  model family. Once it lands the card gets a fresh set of build attempts, once per card. After a re-cut, or if it
  says "right as written", the ladder goes on: the other family once, then the plain choice.
- The merge job knows the task id `<n>.r`: it may replace the manifest of a task whose build has not landed and add
  acceptance tests that fail. It never edits a landed acceptance test; it retires one by deleting it and naming it
  under `retires` in the new manifest. The id lands once.
- A card the owner sent back with "simpler" is re-cut next (the run must narrow the task; "right as written" parks it
  for a person) and holds its dependents. No builder runs on the old spec.

### Fixed
- A re-cut may only narrow: every path of the new manifest must lie inside the old manifest's paths (`**` cannot
  replace `src/**`) and no risk label may be dropped. It can retire only its own task's landed acceptance tests.
- The card shows which answer the re-cut gave: "narrowed (pull request N)", "right as written: <line>" or "no
  answer (counted as a failed run)", on the page and in `factory status`.
- The plain choice offers `simpler` only while the id `<n>.r` has not landed; after that it offers `drop` and
  `more`, and `--choice simpler` is refused with the reason.
