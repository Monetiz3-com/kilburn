### Added
- A task in a wave file may name the task it replaces or continues with `replaces` (as `wave-1/a`), and `plan check`
  says what is wrong with the links: a key that is not a task's, a cycle, a chain of more than ten. It notes, and does not
  refuse, a link whose two tasks serve no requirement in common and a key that is not in the plan (that key must be a
  task that has a card; the plan check cannot read the cards). Nothing the queue opens changes yet: the bound on
  replanning one goal waits for the verdict counts of the review work.
- The setting that will bound the replans of one goal is guarded before it exists: raising it, and setting it to 0 (no
  limit), will each be said as a weakening.
