### Added
- `tests/walk.py` and `tests/test_end_to_end.py`: one small project walked through set-up answers, the plan check, the
  queue, spec, spec check, build, gate, build check, the owner's record, landing, the page, staging, promotion and a
  lesson, on the in-memory GitHub with scripted agents and a real local origin. Each step has a plain-words name; taking
  away the code of a step makes the walk stop at that step by name. Two steps wait for tasks not built (T12, T19) and are
  marked as expected failures; the walk fails if one passes before its marker is taken off.
- `factory demo` prints the same walk step by step in plain words, with no network and no model, and exits non-zero when
  a step failed.
- After the steps that change what the owner sees, the walk also reads the page: the card is listed after the spec is
  written, the owner's list names it with its exact version while the machine waits for the record, a landed card
  leaves that list, the staged version is offered for promotion, and the page says it was released.
- `factory demo` exits non-zero until every step is done: a step that waits for a task not built counts as not done.
- The test helper that runs git now reports git's own message when a command fails, so a failure under load can be
  diagnosed from the traceback.
- With T12 and T19 built, the walk's two expected failures are real steps and the demo ends with every step done: the
  plan is opened with `plan open` as a pull request with its card, read by the plan checker, approved by the owner's
  record and landed on main (the queue then reads the wave from main); and a card that cannot be built is parked, the
  page offers its choices, the owner's record drops it, the machine writes the choice to the card and the runner
  closes it. A removal of `plan.open_change`, `runner.release` or the records reader fails the walk at that step.
- A second walk, of a half-built project with an old process of its own, runs after the first: `adopt` writes the facts
  and names the old process's pull request as not the factory's; a task is observed beside the old checks (nothing
  lands, nothing is written on the old work); with `lander: old` the machine hands the approved change to the old
  queue and does not merge; the old queue lands it. `factory demo` runs both walks.
- Every owner decision in the walks is written for exactly what the page offered (item, version and values read from
  the page data); with no offer the step fails with "the page offers the owner nothing for ...".
- One more step in the first walk: a card nobody planned, opened by the owner and naming the one file it may change, is
  sorted as urgent by the sorter role, its task lands by itself, the builder builds first and the build is reviewed
  after, and it lands. Removing the sorter's verdict fails the walk at that step.
- The first walk now has two requirements: the first plan holds one task (the first wave of a new project holds one),
  a second plan adds the second requirement's task and the queue opens its card, and a third plan changes that
  requirement. Only its card goes back (the planning side re-cuts it, its build approvals are dismissed); the other
  card keeps its approvals and the page still offers it. After the plans landed the first card's branch is brought up
  to date, its head changes, and the owner answers the version the page offers now.
- The machine's own state files (`page.json`, `planted.json`, `side_waits.json`, `step_errors.json`) are in the
  `.gitignore` that set-up writes: without that a plan pull request opened from the project's checkout was refused as
  also changing them.
- The removal cases (fifteen, each takes away one piece of code and names the step the walk must stop at) run in
  worker processes four at a time, so the file runs in about 140 seconds rather than six minutes.
- After every step the walk reads the page and requires it to offer the owner exactly what GitHub's facts say waits
  for the owner (a checked plan, a checked build, a staged version not yet in production, a parked card), worked out
  from pull requests, reviews and statuses and never from the page. A plan that lands without the owner, an offer that
  is never withdrawn, a skipped build check, a card that is not closed and a page that is not written each fail the
  walk at their own step.
- The urgent fix is checked on its own pull requests: no reviewer looked at its task before it landed (built first),
  its build has the build checker's approval at its head (reviewed after), and the fix is on main. Removing that review
  fails the walk at that step. The removal of the runner's closing of a card is now a change to the product's runner
  step, not to the stand-in.
- The walk's second wave carries its limits and the number it should move, as a wave after the first landing must.
- Every "an agent ran" check now names its own card or branch: the walk keeps a log of each agent run with the branch
  it was about, so a step never passes because something ran earlier for another card.
- Two scenes: the first build leaves an empty file, the gate refuses it on its acceptance test and nothing reviews or
  offers that head, then the builder is asked again; the first plan carries an open question, the plan check refuses
  it and nothing reads it, then the fixed plan is pushed. Removing the grade of a build, or the plan check, fails the
  walk at its own step.
- More scenes, each with a removal that fails the walk at its own step: a spec that names an acceptance test it never
  wrote is refused and written again; a risky second card is not offered to the owner until the planning side has
  reviewed it as well as the check; the lesson step now proposes one real lesson from the one miss two cards shared
  (and nothing else); and the walk runs on the settings its own set-up step wrote, with only what set-up does not ask
  for added.
- The walk now holds a product source file and one hidden check: the check is copied to the machine, kept out of the
  repository and every pull request, and the planted fault is caught by it. The risky second card now lands: with the
  owner's approval but the planning side's look taken back, the merge job refuses it; with both looks it lands. A
  second ordinary card is in flight while the urgent fix lands, and the fix does not wait for it (the runner works
  every card each pass, so there is no queue order to prove beyond that).
- The attack class runs inside the walk, each as a step with a removal case that fails the walk at that step: editing
  the runner's state comment to zero changes nothing; an unsigned record in the owner's name does not land a card (the
  walk now runs on the signed path, every press made by the approval function); a judging command that always passes
  is refused; a change waiting for the owner does not keep the machine loop awake; a card whose state comment was
  deleted is held in words and nothing runs on it. One step waits for a task not built yet: a card held for a cut
  or edited record offers the owner nothing on the page.
