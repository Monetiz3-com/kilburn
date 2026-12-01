# Build wave 3: five tasks

This is a plan, as of 25 November 2026, for wave 3 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

The five tasks after [wave 2](BUILD-W2.md), in order, under the same rules. They bring the code into line with steps
3, 4, 5, 8, 9, 10 and 11 of the [Master PRD](PRD.md): who checks, who reviews, who approves, and where the next
card comes from. A task here may be adjusted when wave 2 lands; the coordinator edits this file, not the builder.

## T6. Re-cut: the planning side rewrites a task that keeps failing

- **Why:** a task that fails three times is usually cut wrong, and trying again with the same text repeats the miss.
- **What:** when the build side runs out of attempts, the next rung is a re-cut, before the other model family
  tries: one run on the primary side that reads the card, the spec and the evidence of each failed attempt, and
  either narrows the task (a spec change, through the spec stage as any spec) or says in one line why the task is
  right as written. A narrowed task gets a fresh set of build attempts, once per card. Then the ladder goes on as
  built in T3: the other family once, then the plain choice.
  A card the owner sent back with the choice "simpler" (T3) waits for this run, which for that card must narrow
  the task: "right as written" is not an allowed answer there.
- **Where:** `scripts/sfk/flow.py` (the ladder), `runner.py`, a `recut` role in `agents.py` and `common.py`.
- **Done when:** after three failed attempts the re-cut runs exactly once; a card that was re-cut and fails three
  more times goes to the other family and is not re-cut again; "right as written" moves straight to the other
  family; the re-cut run cannot change files outside the spec and acceptance paths; a card
  waiting on "simpler" is re-cut and no builder runs on its old spec.
- **Not building:** splitting one card into several (the re-cut may only narrow).

## T7. Checks by the building side, review by the planning side only on risky work

- **Why:** the agreed process has a second pair of eyes on every spec and build (steps 3 and 9), and keeps the
  planning side's review (step 10) for risky builds. Today the planning side reviews every build.
- **What:** two check-only roles on the secondary side, signed in as the reviewer account: `spec_checker` after a
  spec is written and `build_checker` after the gate passes. Each reads the exact version, runs what the author
  says passes, and posts one review: changes needed, with the evidence (the card goes back and the round counts),
  or clean. The runner records a clean check in the card state with the version it was for, so a later review by
  the same account does not erase it. A plain build needs a clean build check; a risky build also needs the
  primary side's review. Where the risk table says two reviews and only one reviewer account is set, two reviews
  means the check and the review came from different model families on the same version, and the card is not
  sent to a person for want of a second account. With two reviewer accounts the present rule stands.
- **Where:** `scripts/sfk/flow.py` (`review_need`, `decide`, `spec_step`), `agents.py`, `common.py` (roles),
  `mergejob.py` (the same rule when it counts approvals, read from main).
- **Done when:** a plain build with a clean check reaches the owner without a primary run; a risky build does not
  until the primary side has also approved that version; a new commit after the check voids it; a checker cannot
  push to the branch it checks; with one reviewer account and one model family configured, a risky card is refused
  with the reason in plain words.
- **Not building:** a second reviewer account, or any change to which model tool each side runs.

## T8. The owner's approval on every card, tied to its exact version

- **Why:** step 11: a person approves every card. Today the owner is asked only when the risk table says so.
- **What:** a setting on main, `owner_approval`: `every` (default) or `risk`. With `every`, nothing lands until an
  approval for the exact version exists from an identity listed in `owners` or `approval_accounts` on main (the
  second is for the dashboard's own identity, built later). An approval for an older version does not count; a
  clean merge of main keeps it, as it does for reviews. `factory page` lists what is cleared and waiting for the
  owner, each with its version and whether it is plain or risky, plain ones grouped so they can be approved
  together. An approval by an agent account never counts, whatever the settings say.
- **Where:** `scripts/sfk/flow.py` (`merge_wait`, `review_need`), `mergejob.py` (`missing_approvals`), `page.py`.
- **Done when:** a plain card with a clean check and no owner approval does not land; with the approval on that
  version it does; a new commit voids it; an agent account listed by mistake in `owners` is refused with the
  reason; the page shows the waiting cards first.
- **Not building:** the button and the sign-in (the dashboard), or approval of plans and specs (next wave).

## T9. The queue: the next card comes from the approved task list

- **Why:** step 5. Cards are opened by hand today; the order and the dependencies live in someone's head.
- **What:** `factory queue` reads the approved wave file on main (one JSON file per wave: for each task an id, a
  title, the goal, the acceptance lines, the paths it may change, its risk labels and the ids it depends on) and
  opens a card for each task whose dependencies have landed, up to the number of builders set. It never opens a
  task twice (the card carries the task id; the queue reads the cards it opened). A task whose dependency is
  parked or dropped is shown as waiting on it. A wave file that names an unknown dependency, a cycle or the same
  id twice is refused as a whole, with the line.
- **Where:** a new `scripts/sfk/queue.py`; `factory machine --once` calls it after landing.
- **Done when:** with two builders and five tasks where the third depends on the first, two cards open, and the
  third opens only when the first has landed; running it twice opens nothing new; a cycle is refused; a dropped
  dependency shows as the reason its dependents wait.
- **Not building:** writing the wave file (the plan chat, next wave), or re-ordering by priority.

## T10. Hidden acceptance checks

- **Why:** a builder who can read every check can satisfy the check without doing the task. The owner agreed that a
  few checks the builder never sees are the default.
- **What:** a setting on main names a directory outside the repository on the checks machine and the command that
  runs one hidden check. At grading, after the open checks pass, the machine runs every hidden check for the task.
  The result posted on the change carries only each failed check's name and the one public line its author wrote
  for it, never its content or output. Configured but missing or unreadable means not run, with the reason, and
  the change cannot pass. Nothing an agent runs is given the directory: it is not in any prompt, environment or
  worktree, and the guard refuses a command that names it.
- **Where:** `scripts/sfk/mergejob.py`, `hook.py` (the guard), `common.py` (settings, in the rule keys read from
  main).
- **Done when:** a change that passes the open checks and fails a hidden one is failed with the check's name and
  public line only; the output of the hidden check appears nowhere on GitHub; a missing directory is "not run";
  the directory appears in no agent prompt or environment; a task with no hidden checks grades as before.
- **Not building:** writing the hidden checks (the planning side does, in the plan chat) or syncing them to the
  machine.

## Rulings made while the wave was built

- **T6.** A re-cut has its own id, `<n>.r`, at most once per task and only while the task's build has not landed.
  It may replace the task's manifest and add acceptance tests; it retires a landed acceptance test by naming it and
  never edits one. The run either opens a pull request or posts one comment that starts
  `RECUT: right as written - <one line>`; neither is a failed run. The re-cut role is on the primary side and signs
  in with the builder account, as everything agents write does; it is checked by the other model family.
- **T7.** A check is a real review by the reviewer account on the exact version, approved or changes requested,
  whose first line is `Factory check: <role>`; a planning-side review starts `Factory review: <role>`. One
  function, used by the flow and the merge job, takes the latest review per version, account and kind. A plain
  build needs an approved check. A risky build needs two reviewer accounts where two are set; with one, an approved
  check and an approved review on the same version from roles on different model families. `doctor` says which of
  the two is in force. No status is added and the merge job reads no card state.
- **T3, tightened here.** A card waiting for a simpler version holds its dependents.

## After this wave, one line each

The plan chat and its files (requirement, Master PRD, task list, adoption of a half-built project, the change
path); approval of plans and specs on the page; the dashboard function and its sign-in; the checks machine in the
owner's cloud account, waking and sleeping; release to production and rollback; skills installed into both model
tools and the set-up conversation; one engine, and the documents brought into line.
