# Build wave 4: the plan, adoption, change and unplanned work

This is a plan, as of 25 November 2026, for wave 4 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Steps 1a, 1b, 1c and the change path of the [Master PRD](PRD.md). The same rules as [wave 2](BUILD-W2.md): test first,
standard library only, every subprocess through `common.run`, fail closed, settings that judge a change read from
main, one change note, all three checks clean before the commit. A task may be adjusted when the wave before it lands;
the coordinator edits this file, not the builder.

The plan itself is a conversation between the owner and the primary model, guided by the skills under `skills/flow/`.
These tasks build what the conversation writes into, what checks it, and how it is approved. Agents write every plan
file under the builder account; the other model family checks it under the reviewer account; the owner approves.

## T11. The plan files and their check

- **Why:** a plan that leaves a doubt open breaks later. The check refuses a plan that is not finished.
- **What:** three kinds of file on main: `docs/plan/requirement.md` (the requirement in the owner's words, the
  decisions made, the open questions), the Master PRD with one line per requirement and a stable id (`R-1`, `R-2`),
  and one `docs/plan/wave-<n>.json` per wave in the form T9 reads, where each task also names the requirements it
  serves. `factory plan check` refuses: an open question or an unfinished marker anywhere in the three; a requirement
  id used twice, or one that was on main and is gone (an id is retired, never deleted or reused); a task that names no
  requirement or an unknown one; a requirement of this wave that no task serves; a task with no goal or with fewer
  than one or more than seven acceptance lines; a wave larger than the wave size in config.
- **Where:** a new `scripts/sfk/plan.py`; templates for the three files under `templates/plan/`.
- **Done when:** each refusal above has a test that names the file and line; a finished plan passes; the templates
  themselves fail the check until filled in.
- **Not building:** judging whether a requirement is a good one (that is the conversation and the check by the other
  model).

## T12. A plan is a pull request of its own kind, checked and approved

- **Why:** steps 1a to 1c each end in an approval by the owner, and nothing is built from an unapproved plan.
- **What:** `factory plan open` commits the plan files on a branch the factory creates and opens a pull request of
  kind `plan`, with a card that tracks it. A plan pull request may change only the plan paths. Grading runs `plan
  check`. A `plan_checker` role on the other model family reads it under the reviewer account and posts one review:
  questions and gaps with the line, or clean; there is no limit on rounds while the owner is still answering, but each
  round must change the files or it counts as a failed attempt. It lands only with a clean check and the owner's
  approval for the exact version. The queue (T9) reads a wave file only from main, so only an approved plan is built.
- **Where:** `scripts/sfk/plan.py`, `flow.py` (the card kind and its steps), `mergejob.py` (the kind, its paths, its
  grade), `agents.py` and `common.py` (the role).
- **Done when:** a plan pull request that also touches code is refused; one with an open question is refused by the
  grade; a clean one without the owner's approval does not land; a round with no change to the files counts as a
  failed attempt; a wave file on a branch opens no card.
- **Not building:** the conversation itself, or any page.
- **Also wired here:** the `lessons` kind (`.l`) by the same mechanism: it may change only the lessons file, its grade
  calls `learn.lessons_problems`, and it lands only with the owner's approval.

## T13. Adopting a half-built project: the facts, and observe mode

- **Why:** a half-built project has work in flight, documents that disagree with the code, and a gate of unknown
  speed. The plan must start from what is true.
- **What:** `factory adopt` writes `docs/plan/as-is.json` from the repository and GitHub, with nothing taken from a
  document's own claims: what has landed (from `Task:` lines), the open pull requests and who opened them (left
  alone), each planning document with its size and how long ago it changed against the last product change, the gate
  run twice on main with both times and whether the two results agree, and the tests that pass today (the
  must-keep-working set). A setting `adoption` with `observe` or `enforce`: in `observe` the factory's own gate
  reports beside the project's existing checks and blocks nothing, and the factory opens cards only for new tasks and
  never pushes to a branch it did not create.
- **Where:** a new `scripts/sfk/adopt.py`; `mergejob.py` and `flow.py` for observe mode.
- **Done when:** a gate that passes once and fails once is reported as unstable; an open pull request by a person is
  listed and never touched; in observe mode a failing factory grade is reported and does not stop a landing; a push to
  a branch the factory did not create is refused.
- **Not building:** the as-is report in words (the primary model writes it from this file), or the cut-over.

## T14. The change path: only what a change touches goes stale

- **Why:** a changed requirement must reopen exactly the work that served it, and nothing else.
- **What:** `factory change impact` compares the requirements on a plan pull request with main and lists, for each
  changed or retired requirement, the tasks that serve it, and for each task its spec, its acceptance tests and its
  approvals. When the change lands, an open card for such a task goes back to the spec step with its approvals void
  and a note naming the requirement; a landed task gets a follow-up task in the next wave file check (the plan check
  refuses a change that leaves a landed task's requirement changed with no task serving it). Cards that serve only
  untouched requirements keep their evidence and approvals. An acceptance case that has landed is never edited: a new
  case retires it by naming it, and the grade refuses an edit to a landed case.
- **Where:** `scripts/sfk/plan.py`, `flow.py`, `mergejob.py`, `tasks.py` (the `retires` field).
- **Done when:** changing one requirement of three sends back only the card that serves it; the other two cards keep
  their approvals; an edit to a landed acceptance case is refused; a case that retires another passes and the retired
  one stops running.
- **Not building:** rewriting the tasks (the conversation does).

## T15. One way in for work that was not planned

- **Why:** a defect, an urgent fix, a small change and upkeep each need fewer steps than a planned task, and the owner
  must not have to choose the path.
- **What:** any new card without a kind is sorted once by the primary side into one of five kinds: change, defect,
  urgent, maintenance, small. Each kind runs the subset of steps and has the bound given in the table in the [stress
  test](STRESS-TEST.md): a change goes to the plan (T14); a defect must first land a test that fails by showing the
  fault; an urgent fix builds first and is reviewed straight after, with one attempt before a person is asked; a small
  change has no spec and is refused, and sorted again as a change, if it is larger than the size in config or touches
  a risky path; maintenance is batched. A landed commit with a `Reverts: <task>` line takes that task out of the
  landed set and off the done list.
- **Where:** `scripts/sfk/flow.py` (one table of kinds, steps and bounds), `runner.py`, a `sorter` role, `tasks.py`
  (`Reverts:`).
- **Done when:** each kind has a test that walks its steps; a small change that touches a risky path is sorted again;
  a defect with no failing test does not reach the build; a reverted task no longer counts as landed; a card is sorted
  exactly once.
- **Not building:** a page for intake.
