### Added
- `factory adopt` writes `docs/plan/as-is.json` from the repository and GitHub alone: what landed (from `Task:` lines),
  the older commits that have none (listed once), every open pull request with who opened it and whether the factory did
  (ordered smallest first, with the evidence class of its checks), each planning document's size and how many hours it
  is behind the last product change, the files documents name that the code does not have, the gate run twice on main
  with both times and whether the two agree (a gate that passes once and fails once is reported unstable), the tests that
  pass today (`must_keep_cmd`), and the label to use when open issues already carry the factory's.
- A factory that acts only on what it created. A pull request on a branch the factory did not create (not `task/<id>`
  by a factory account) gets no status and no comment from the machine and is told "not run: not created by the
  factory"; the factory refuses a push to such a branch. While `project` is `existing`, a card counts only if the queue
  opened it or `trusted_cards` (on main) names it, in the runner and on the page.
- `adoption: observe`: the factory grades as usual but says what it would have done under its own context,
  `factory/observe` (`would have failed: <reason>` or `would have passed`, once per head and main). It posts nothing under
  `factory/grader` and merges nothing: landing belongs to the old process while the project is adopted. A scan that finds
  a secret is listed first on the page. `enforce` (the default) decides as before.
- One list of the branches the factory creates (`flow.FACTORY_BRANCH`: task, plan and lessons branches and the set-up
  branch); the machine and the runner leave every other branch alone, and the runner will not launch an agent for a
  branch a person's pull request is on.
- `id_pattern` (on main): a project keeps its own task and requirement ids. `factory adopt` also lists where two
  documents give one id two different states.
