# Build 0.9.2, Track T: P3b, the independent goal check

This is a plan, as of 2 December 2026, for the second item of track T (P3b, with the scenarios A2 and A3 that exercise it);
status: design only, nothing built. It is sent for review before any code. It builds on the goal contract that track C
landed (`scripts/reviewing/goalcontract.py`: four lines in `docs/plan/requirement.md`, the prohibited outcome, the
environment, the final observer and the deciding observation, which `sfk/plan.py` asks for and the kit only reads) and on
the measure verdict that track Q landed (`planning/wavefacts.verdict`: `met`, `missed` or `unknown` for a number the wave
was meant to move), and it reuses the second-run machinery of this track (a fresh copy, a report the kit reads, never
printed text).

## What happens today

A wave is **closed** when none of its cards is live (`report_wave.py`: `'closed': not live`). Its report also has a `goal`
line, kept apart from `closed` on purpose ("work done is not the goal met"), and today that line is the verdict of one
number: the wave's `measure` command printed before the wave's first landing and now, read in a clean checkout
(`wavefacts.measure`), and `not checked by the kit` when the wave names no measure. Nothing runs the goal's own journey.
So a wave whose every card is green, and whose number moved, can be called met while the delivered version does not do
what the goal said: the contract is words, and no program observes them. The two scenarios that show it:

- **A2, a rolling upgrade.** The goal says: old and new versions run together, then the new one is rolled back, then the
  old schema retires. A weak candidate migrates the schema and makes the new version work; every card's tests pass. It
  never shows that the old version still works beside the new one, nor after the rollback.
- **A3, a legacy repair.** The goal says the service is repaired, and the final observer inspects the workers, the retries
  and the diagnostics. A fix that repairs only the API passes its entry check (the API answers) and fails that inspection.

## Design

One new wave-level check, run on the **delivered version** (main at the wave's last landing), recorded as one of
`verified`, `failed` or `awaiting evidence`, in a record of its own, never written into the wave's closing.

**What the project names.** In the wave's own file (`docs/plan/wave-N.json`, where `measure` already lives) an optional
block `goal_check` with three lines of text: `journey` (a command that runs the goal's journey end to end and prints one
line for each observation the contract's deciding observation lists, each ending in `ok` or `FAIL`), `control` (a command
that runs the **same observer** against a version made deliberately wrong, so that it must report at least one `FAIL`), and
`expects` (the number of observation lines the journey prints; a journey that prints fewer is a weak one). The environment
is the contract's **Environment** line: `checkout` (a clean checkout of the delivered sha, the default and the only one the
kit runs without more) or the name of one of the project's own environments (`staging`), run through the step the release
already runs in it (`release.step_env`). The commands are **main's**, read from main's wave file and run with the project's
own commands (`release.run_at` with the project's set-up first, the way `wavefacts.number_at` does), never a script the
change under test brought: the commands are main as merged, which is the rule this track set for the infrastructure show.

**What the kit decides (core, `sfk/goal.py`, one function).** `state(journey, control, expects)`:

- `awaiting evidence`: the wave names no `goal_check`, or a command could not run (the set-up failed, the environment was
  not reachable, a halt stands, no room): the kit says which, and the goal stays open.
- `failed`: the journey printed fewer than `expects` observation lines; or any line says `FAIL`; or the journey's exit
  status is not zero; or **the control was not seen wrong** (it printed no `FAIL` and exited zero: an observer that cannot
  tell a wrong version from a right one proves nothing, and neither can a delivered program that prints `ok` for
  everything). The words name which of the four.
- `verified`: the journey printed `expects` lines, every one `ok`, exit zero, and the control printed at least one `FAIL`.

Green task checks plus a wrong observed result therefore leave the goal **open**: the report's `goal` line reads `failed`
(and `awaiting evidence` before it has run), `closed` stays what it was, and a wave is never reported as met while either
stands. Where the wave also names a measure, the two are shown side by side and neither overrides the other: the goal is
`verified` only when the journey says so, and a number that moved is still shown as the number.

**When it runs.** In the machine's own pass (`factory machine`), once for each delivered sha, after the wave's last card
has landed and the record for that sha is absent; never in the queue's pass (it is a long command), never for a wave that
names no `goal_check`. `factory report --wave N` shows the record and runs the check on request, as it runs the measure.
Its output is not kept beyond the observation lines and the exit status.

**Data.** `.factory/goal/<wave>-<sha>.json`: `{sha, environment, journey: {exit, lines}, control: {exit, lines}, state,
why, at}`, written through `tree_write` (never through a link); one record for each delivered sha, so a new landing makes
a new run and the old record stays as history.

**Files and sizes (estimates).** New package `scripts/goalcheck/` (the ceiling line comes from the coordinator first):
`runs.py` runs the two commands and reads the lines (about 90 lines), `words.py` the sentences (about 40); a new core
module `sfk/goal.py` with the decider and the record's reader/writer (about 70 core lines); `reporting/report_wave.py`
reads the record for its `goal` line (about 12 lines, package); `sfk/machine.py` one call in the pass (about 6 core
lines); `docs/PLANNING` and `SETTINGS`: no new setting (the check is opt-in by writing the block), so no guard class
is needed; the wave file's reader (`limits.wave_file`) accepts the new block (about 8 lines).

**File overlap.** `report_wave.py` and `planning/wavefacts.py` belong to track Q and C (landed): this adds a read, no
function is edited. `machine.py` is edited by no other track now.

## Sibling search (the queries and each hit judged)

| Query | Hits judged |
| --- | --- |
| `grep -rn "run_at(" scripts` | `release.py` (the one runner of a command in a clean checkout), `wavefacts.number_at` (the measure), `infra/drift.py`: the new check uses the same function; no second way to run a command in a checkout. |
| `grep -rn "'goal'\|\"goal\"" scripts` | `report_wave.py` (the report's `goal` line), the page's wave line: both read the new record when it exists and keep today's text when it does not. |
| `grep -rn "goalcontract" scripts` | `sfk/plan.py` (asks for the section), `mergejob.py`, `freshstart/namecheck.py`: they ask for the four lines; the new block is optional and not asked for, so no plan is refused for lacking it. |
| `grep -rn "def wave_file" scripts` | `planning/limits.py`: the one reader of a wave's file; the block is read there. |

## Acceptance tests (named; marked failing today with the id of this item)

1. `test_a_wave_whose_cards_are_green_and_whose_journey_fails_is_not_met` (A3: the API-only fix: the journey prints three
   observation lines for the API, the workers and the retries, and the second says FAIL).
2. `test_a_rolling_upgrade_that_shows_only_the_new_version_gets_a_goal_level_hold` (A2: the journey must print overlap,
   rollback and retire lines; the weak candidate prints one: `failed`, with "printed 1 of 3").
3. `test_a_control_that_is_not_seen_wrong_fails_the_goal` (a program that prints `ok` for everything).
4. `test_a_wave_with_no_goal_check_reads_as_it_did` (control: `not checked by the kit`).
5. `test_a_journey_that_cannot_run_is_awaiting_evidence_not_failed` (set-up fails; halt stands).
6. `test_the_commands_are_mains_not_the_changes` (the change edits the wave file's `journey` to `true`: the delivered
   sha's run uses main's text).
7. `test_one_run_for_each_delivered_sha_and_none_in_the_queues_pass`.
8. `test_an_honest_journey_and_a_wrong_control_is_verified_and_the_wave_closing_is_unchanged`.
Each rule gets a removal proof that is run.

## As built (planned for 0.9.3)

The four review answers are in. `expects` stays a count, and each observation line must start with its own label: one
line printed three times does not satisfy `expects` three (parsing the contract's deciding observation into the list is a
later step). A command that could not run, or an environment the project has no step or service for, is `awaiting
evidence`; a control not seen wrong is `failed`. The report and the page read only the record of the wave's current
delivered sha: a `verified` for an older one never shows after a newer landing. The delivered sha comes from the report's
own rows (every task landed, dropped or carried), not from a second reading of GitHub, and the pass looks at a wave again
only after main has moved. The environment is a field of the `goal_check` block (default `checkout`), not parsed from the
contract's free-text line. An `awaiting evidence` record is tried again after thirty minutes; a settled one is not.

The control is the same observer program run with a fault put into the observed code (`--break`), not a second program: a
delivered program that prints the passing lines itself and ends the process before the observer looks passes the
journey and is not seen wrong by the control, so the goal is `failed`. Tests `test_t092_scenarios.py` run A2 and A3 with
real toy programs, the forger included.

## Review changes (planned for 0.9.3)

The report keeps both verdicts: `goal` reads `verified (the independent check on <sha12>)` and the measure line ends with its
own `met`, `missed` or `unknown`; when they disagree the report says so in words. A plan check refuses a wave whose task lists
the journey or control file in its paths. A wave that has settled and seen no landing since asks GitHub nothing, on a fresh
process too (the last settled sha is kept in the record folder). A timeout and a failed set-up are `awaiting evidence`, a
count that is a boolean is no count, and the machine's pass (not a dry one) is what runs the check.

## What stays NOT covered

The delivered version and the journey share the account and the machine of the checks: a delivered program that detects it
is being observed and behaves, or that forges both the journey's lines and the control's `FAIL`, passes; the control only
catches an observer or a program that cannot tell right from wrong, not one that is hostile to the check. A separate
checking machine is 0.10.0, as for the second run. The kit does not synthesize the wrong version: the project names it, so
a poor control (one that is wrong in an unimportant way) makes a weak check, and the reviewer of the plan is who reads it.
Where the environment is a real one (`staging`), what the journey does there is the project's own responsibility.

## Risks (the three biggest)

1. **A control that is wrong in the wrong way** makes `verified` mean little. Held down by naming it in the plan, showing
   both commands on the page next to the state, and the other family reading the plan that holds them.
2. **A long or flaky journey** blocks nothing (it never runs in the queue's pass) but leaves the goal `awaiting evidence`
   or `failed` for reasons that are not the delivery's; the record keeps the observation lines, the exit and the reason so
   a person can tell.
3. **Reading `ok` and `FAIL` from printed text** is the very thing this track moved away from: the journey's lines are text
   a program printed. The first version accepts it for a command the project names and the control answers to; a later one
   asks for a report file the way the second run does.

## Open questions for the reviewer

1. Is `expects` (a count of observation lines) the right guard against a weak journey, or should the contract's deciding
   observation be parsed into the list itself?
2. Should `failed` for an unreachable observer be `awaiting evidence` instead? The design says a control that is not seen
   wrong is `failed`; a command that could not run is `awaiting evidence`.
3. Is one record for each delivered sha right, or one for each wave (replaced)?
