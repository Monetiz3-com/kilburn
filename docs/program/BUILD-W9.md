# Build wave 9: what two walk-throughs found

This is a plan, as of 25 November 2026, for wave 9 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Two auditors acted as the owner on the build as it stood after wave 3: one started a brand-new project from one
sentence, one installed the kit on a real half-built project (a copy, nothing written back). Between them they walked
309 cases. 89 had code and a test, 68 were partly covered, 52 were in a task not yet built, 90 were covered by
nothing, and 10 cannot be run without the real model tools or a cloud account. This wave closes the 90, and the
amendments at the end sharpen tasks that would have covered only part of their cases. The same rules as [wave
2](BUILD-W2.md).

## G1. A new project starts green, and set-up proves the gate

- **Why:** a brand-new repository has no tests, so its main fails its own check and the first card is blamed for it.
  And a gate that has never been seen to fail proves nothing.
- **What:** for a new project, set-up writes a starter: one source file and one passing test in the language the owner
  named, with the command that runs it. For every project, set-up proves the gate before the first card: the test
  command passes on main, and fails when set-up plants a deliberate fault in a scratch copy. If either is not so,
  set-up says which in plain words and stops. In runner mode the gate tests main alone once per main version, as the
  machine pass does, and a red main is "not run: main red", never a failed attempt.
- **Where:** `scripts/sfk/wizard.py`, `setup.py`, `gates.py`; `templates/starter/`.
- **Done when:** a new project's first card is not blamed for a red main; set-up refuses a test command that passes on
  a planted fault; a red main in runner mode uses no attempt; the starter passes its own gate.
- **Not building:** starters for more than two languages (Python and TypeScript).

## G2. Set-up finishes the job it starts

- **Why:** set-up stopped at writing files. Nothing reached main, no labels or page existed, and `doctor` ended with
  problems set-up never asked about.
- **What:** set-up also asks, in plain words: the machine's own identity (the account or app that lands work) and
  whether the repository belongs to an organisation; the command that fetches a secret when a service is named; the
  command that sends the daily summary; the page's address. It derives the rest and says what it derived: with the
  machine chosen, landing is by the machine and the owner's approval comes from records. At the end it puts the
  settings on main through one pull request it opens with the builder account, creates the labels and the page issue
  and writes the issue's number, then prints what is left for the owner as numbered steps, each one sentence. After a
  complete set-up `doctor` reports no problem that set-up could have prevented.
- **Where:** `scripts/sfk/wizard.py`, `setup.py`.
- **Done when:** with the in-memory GitHub, a complete set of answers ends with the settings pull request open, the
  labels and page issue created and `doctor` clean; a missing answer is asked for, never guessed; an answer that needs
  something the owner must do outside (an organisation, a merge identity) is named in the closing steps.
- **Not building:** creating accounts, apps or cloud resources.

## G3. One lander while a project is being adopted, and the cut-over

- **Why:** on a half-built project the old process and the factory could both merge, and switching protection on would
  have locked the old one out mid-flight.
- **What:** a setting on main, `lander`: `old` or `factory`. While it is `old`, the machine never merges: an approved
  factory change is handed to the old queue by the label that queue reads, `protect` refuses to run, and the machine
  posts nothing on a pull request it did not create. `factory cutover` walks the drain as a checklist, each step
  checked from GitHub and recorded before the next: the old queue frozen, its last run finished, the old agents
  stopped, the cut-over version written down, the approver rule moved to records, the old checks switched off. It
  prints the way back before it starts and refuses to skip a step.
- **Where:** `scripts/sfk/mergejob.py`, `setup.py` (`protect`), a new `scripts/sfk/cutover.py`.
- **Done when:** with `lander: old` an approved change is labelled for the old queue and not merged; one machine pass
  over a pull request the old process opened posts nothing on it; `cutover` refuses step three while step two is not
  true; after cut-over the machine lands.
- **Not building:** stopping the old process's own machinery (the checklist says what to switch off; a person does
  it).

## G4. Installing on an existing project breaks nothing of its own

- **Why:** installing the skills turned the half-built project's own check red, and the map was appended to an
  instruction file whose own rules forbid that.
- **What:** a setting `project_checks`: the project's own check commands. `install` and `setup` run them after writing
  and undo everything they wrote if one that passed before now fails, saying which. On an existing project they write
  only their own new files unless the owner has recorded the decision that opens the project's rules (one file on
  main, named in config); without it they never touch an existing instruction file, and skills go to the user-level
  folders. `doctor` lists what an older version of the kit left behind: commands that instruction files name and the
  kit no longer has, and skills from an older set.
- **Where:** `scripts/sfk/install.py`, `wizard.py`, `setup.py`.
- **Done when:** an install that turns a project check red is undone and reported; with no opening decision an
  existing instruction file is byte-identical after install and set-up; a command named in an instruction file that
  the kit lacks is listed by `doctor`.
- **Not building:** rewriting the project's own rules.

## G5. Waits that survive a real usage limit

- **Why:** subscription limits last hours. Three waits counted as one attempt, so a four-hour limit used all three
  attempts and parked the card; and every other card on that side still started and hit the same wall.
- **What:** a wait for a usage limit or a sign-in never counts as an attempt; only its deadline ends it. (By a later
  ruling a lost connection is an ambiguous sign: the fourth such wait in a row on one card counts as one attempt.) A
  wait for a usage limit or a sign-in is recorded for the whole side: while it holds, the runner starts nothing on
  that side and every card there shows the same reason. A run cut short because the computer slept (the clock jumped
  by more than the run's time limit) is a wait, not an attempt. Lost connections join the wait patterns. A step that
  raises an error three times in a row on one card puts it in a named wait with a deadline and the error's first line,
  so nothing repeats for ever unseen.
- **Where:** `scripts/sfk/flow.py`, `runner.py`, `common.py`.
- **Done when:** nine waits in a row leave the attempts unchanged; while one card waits on a usage limit no other card
  on that side starts; a run across a sleep uses no attempt; three errors in a row on a step show on the card as a
  wait with the error; the deadline still parks with `retry` and `drop`.
- **Not building:** reading each tool's real reset time.

## G6. The gate for a project that is not Python

- **Why:** a half-built project need not be Python, and its gate may run far longer than half an hour and need
  services. The gate's time limit was thirty minutes, a test that only failed to load was accepted as "fails by running", and the check that a test
  does not import the code it judges read Python only.
- **What:** gate profiles in config, shipped for Python (unittest, pytest) and TypeScript (vitest, jest): which files
  are acceptance tests, the command, the lines that mean "did not run" (a load or import error, no tests found) and
  "ran and failed", and the patterns that mean a test imports code under the task's paths. The time limit comes from
  the measurement adoption takes (twice the slower of the two runs, at least the default). A setting names the
  commands that start and stop the services the tests need; they run on the machine around the grade, and a service
  that does not start is "not run", not a failure.
- **Where:** `scripts/sfk/common.py`, `mergejob.py`, `adopt.py`.
- **Done when:** a vitest file that fails to load is refused as not run; a TypeScript test that imports from the
  task's paths is refused with its line; a gate slower than the default limit is given the measured one; a service
  that fails to start blames no change.
- **Not building:** more languages; they are a profile away.

## G7. The queue keeps builders apart and does not bury the owner

- **Why:** two cards on the same files were opened at once, and nothing stopped the list waiting for the owner from
  growing without end.
- **What:** the queue does not open a task whose paths overlap a live card's; it says which card it waits for. A task
  with no paths is refused. When the items waiting for the owner reach the number in config (five), the queue opens
  nothing more and the page says so. A card closed by hand leaves its dependents waiting with that as the reason and a
  plain choice for the owner, not stranded in silence. A hold has a deadline, after which it is a page item again.
- **Where:** `scripts/sfk/queue.py`, `page.py`.
- **Done when:** two tasks on overlapping paths are never live together; with five items waiting the queue opens none;
  a hand-closed dependency shows as the reason; a hold past its deadline returns to the page.
- **Not building:** priorities.

## G8. The plan covers the whole product

- **Why:** the page said one hundred percent done while two of three requirements had no task at all.
- **What:** `plan check` refuses a requirement that is not retired, is served by no task in any wave file, and is not
  on the plan's "later" list with a reason. The first wave of a new project holds one task. Each task also says what
  it must not change, how it is undone, and its size; a task above the size limit is refused. The templates gain the
  sections the plan needs and the check requires them filled: the architecture in a few lines, the outside services
  the product depends on, and the project's README. Progress on the page is requirements served by landed tasks over
  requirements that are not retired.
- **Where:** `scripts/sfk/plan.py`, `templates/plan/`, `page.py`.
- **Done when:** an unserved requirement is refused with its id; a first wave of two tasks on a new project is
  refused; a task with no undo line is refused; with one of three requirements landed the page says one of three.
- **Not building:** estimating size (the planning side writes it; the check only reads it).

## G9. A failure is checked once before it counts

- **Why:** a change that fails once and passes once was blamed like a real failure, and a change that fails the same
  way twice was run a third time.
- **What:** when a grade fails, the machine runs it once more on the same version before counting anything. Pass on
  the second run: the change goes on, marked unstable on the page with both results. Fail with the same first failing
  line as the attempt before: the remaining attempts on that rung are skipped and the card moves up the ladder with
  that line as the reason. When the spec side reaches its round limit, the planning side decides once, and its reason
  is recorded, before the card is parked.
- **Where:** `scripts/sfk/mergejob.py`, `flow.py`, `runner.py`.
- **Done when:** fail-then-pass counts no attempt and shows as unstable; the same failure twice moves up the ladder
  without a third run; a spec at its round limit gets exactly one deciding run.
- **Not building:** finding which test is flaky.

## G10. The wave report

- **Why:** the Master PRD's goal is measured per wave, and nothing produced the measure.
- **What:** `factory report --wave N` computes, from GitHub and main alone: tasks landed, dropped and parked; for
  each, the hours from card to landing, attempts, review rounds, waits and their reasons, and whether it was reverted;
  the number of agent runs and their minutes by role (the cost record, since subscriptions have no bill per run); the
  owner's decisions and how long each waited. It is computed each time from GitHub and main and shown on the page;
  nothing is written or kept (a later ruling: status is computed, never written). A wave closes only when every task
  in it is landed, dropped or carried into the next wave by name.
- **Where:** a new `scripts/sfk/report_wave.py`, `queue.py`, `page.py`.
- **Done when:** the report for a wave with one landed, one dropped and one parked task shows all three with their
  numbers; a wave with a live task does not close; the same facts give the same file.
- **Not building:** money figures.

## G11. Every message the owner sees says what happened and what to do

- **Why:** both auditors met messages only an engineer could act on: a variable name with no explanation, a hash as a
  reason, a terminal command as the only way forward.
- **What:** every message `doctor`, set-up, a park comment, a refusal or the page shows to the owner has three parts
  in plain words: what happened, what it means, what to do next. A setting's name may follow in brackets, never lead.
  A reason is words, never a hash: "the tests still fail", with the version in brackets. A park comment names the
  choices in words; the terminal form is shown only when no page is set. A choice that is no longer allowed is not
  offered. `doctor` also checks that each model tool is signed in by running it once with a one-line prompt and a
  short time limit.
- **Where:** `scripts/sfk/setup.py`, `flow.py`, `page.py`, `wizard.py`; one test file that collects the owner-facing
  messages.
- **Done when:** the collected messages contain no bare variable name, hash or command as their first words; a parked
  card whose "more" is used does not offer it; `doctor` reports a tool that is installed and not signed in.
- **Not building:** translations.

## G12. Hidden checks are written, kept apart and proven

- **Why:** the machine can run hidden checks, but nothing writes them, moves them to the machine, or shows that they
  catch anything.
- **What:** the plan skill has the planning side write a few hidden checks per wave from the requirements, into a
  folder outside the repository. `factory hidden sync` copies them to the machine's hidden folder through a command
  from config, and refuses a check whose text appears in the repository. Once per wave the machine plants one known
  fault on a scratch copy of main and runs the open and hidden checks against it; a wave whose checks all pass on the
  planted fault is reported on the page as "the gate did not catch a planted fault".
- **Where:** `scripts/sfk/mergejob.py`, a small `hidden.py`, `skills/flow/plan-tasks.md`.
- **Done when:** a hidden check also present in the repository is refused; the planted fault is caught by a working
  gate and reported when it is not; nothing about a hidden check's content reaches GitHub.
- **Not building:** choosing the fault cleverly (a fixed list of simple faults).

## G13. What was agreed and is in no task

- **Why:** three agreed points lived only in a skill or nowhere.
- **What:** the review of a risky build includes the security review: the risky reviewer's prompt carries that skill,
  and a test fails if it does not. The spec for a risky task must fill the sections the spec skill lists for risky
  work, and the spec check refuses one that leaves them empty. The guard that makes an agent state the facts before it
  edits stays switched off: the trial it came from showed no effect; the Master PRD's decisions say so.
- **Where:** `scripts/sfk/agents.py`, `skills/flow/`, `docs/program/PRD.md`.
- **Done when:** removing the security skill from the risky reviewer's prompt fails a test; a risky spec with an empty
  required section is refused; the PRD records the guard as not built, with the reason.
- **Not building:** the guard.

## Amendments to tasks not yet built

- **T8.** An account that agents sign in with can never be an owner: refused when the config is loaded and at set-up,
  with the sentence "the owner approves on the page, not with an agent's account".
- **T12.** The queue opens nothing while `plan check` reports a problem on main, so an unfilled template never becomes
  a card. On an existing project the plan pull request adds a line at the top of each old status document pointing to
  the page.
- **T13.** The machine and the runner act only on what the factory created: a pull request on a branch the factory did
  not create gets no status and no comment, and a card counts only if the queue opened it or a person with write
  access marked it trusted. If open issues already carry the factory's label when set-up runs, set-up picks another
  label and says so. `adoption: observe` and `project: existing` are read where they matter. A setting `id_pattern`
  lets the project keep its own task and requirement ids; work that landed before adoption is listed once in the as-is
  file, since it has no `Task:` lines. The as-is file also orders the first wave (smallest and safest first), marks
  each check's evidence class, and lists where documents disagree with the code or each other.
- **T14.** One change of requirements is open at a time; a second waits and says for which.
- **T15.** An urgent fix touches only the files its card names and is refused beyond them; a red main is fixed before
  any other urgent work; maintenance is at most one card per wave.
- **T16.** The page reads card state by the configured runner login, not by whoever runs the page; it shows the reason
  and the choices in words for everything that waits, attempts against the real limit, when the machine and the runner
  last ran, and a one-screen summary of a plan waiting for approval.
- **T19.** Each choice on a parked card is a record the page's button writes; no terminal command is needed anywhere
  in the owner's path.
- **T20.** A spec landing is not listed as a task landing; the "last sent" mark is on GitHub, not in a local file;
  with no page set the summary says where to look instead.
- **T23.** With no production command set, promotion is refused and the page says "production is not set up yet".
- **T28.** A user-level skill folder is shared by every project on the computer: the stamp names the project and kit
  version, and `install` refuses to replace another project's newer set without being asked.
