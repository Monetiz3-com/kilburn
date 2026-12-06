# 0.9.2, track C: what a review may send back, how many rejected heads a task may have, and the goal contract

This is a plan, as of 2 December 2026 and revised the same day after an independent review and a second audit, for track
C of the 0.9.2 landing; the maintainers keep it, and its status is: P2 is built (the change that carries this line), P1 and P3a are planned and not built. It was
made to be reviewed before anything was built. The failing tests that fix its behaviour are in
`tests/test_0_9_2_c_review_verdicts_and_contracts.py`: each test of a rule that is not built is marked `expectedFailure`
with its item (`F9 / KI-78`, `P1`, `P3a`), and the controls (what holds today and must still hold) are plain tests. The mark
comes off in the change that builds the item (the `F9 / KI-78` marks are off: P2 is built). [KI-78](BUILD-PLAN-0.10.0.md#ki-78) is the known issue of item P2.

The builder's read-back, which an earlier version of this design put here, is not in 0.9.2: a builder passes it by copying
the manifest back. It moves to 0.9.3 as **P3a-readback** (so that it is not confused with the audit's "P3b", the independent
final demonstration of the goal, which is 0.9.3 as well). Its cut-down sketch is at the end.

## What is decided

By the owner and the coordinator, and not reopened here:

- **P2 (F9, KI-78), on for everyone.** A change request counts only when it names a blocker. Anything else is not a round.
  The words alone decide nothing: an invented or unserved id is refused.
- **P1, no setting of its own** (the owner's ruling), built on the identity track A's T11 and T15 give a round: a verdict is a
  **distinct rejected candidate head** for a side, counted in the runner's own ledger into `max_review_rounds`. Approvals never
  count; a limit never grants a pass; a P2 hold is one more head.
- **P3a, the goal contract**, asked only when a plan is opened, checked or reaches its card's gate (never in the queue's pass),
  of a project that has not built yet or that opts in by writing the section.

Ruled after the reviews (all built into the text below):

1. Plan card reviews keep the old reading in 0.9.2: a plan review judges the whole plan, and a requirement id is not its
   unit. Noted for 0.9.3.
2. P1 was first a setting only, `review_verdicts_max`, 0 = off; the owner's ruling dropped it (see P1 below): a hold counts into the limit the card already has.
3. P3a is asked of a project with no landed build, or one that already holds `## Goal contract`, and only at plan open, plan
   check and the plan card's gate. A plan that is not changed, and a project with a landed build and no section, keeps
   running untouched, and the queue's pass never asks.
4. The advisory follow-up is one card for each card, updated with each new head's suggestions, never one for each head; the
   page shows one line for each such card, "suggestions only, nothing blocking", with a link, once the card exists.
5. A predecessor guarantee is one acceptance line of a task in `depends`, named `<task key>#<k>`, with `depends:<key>` in
   the requirement signature.
6. The changed-hunk rule is withdrawn. A blocker's evidence is one of four forms (below), because a line number is
   misleading for a runtime fault and an inherited defect lies in a file the pull request did not touch.
7. A review that names no valid blocker is a third state, `advisory`, never `approved`.
8. The runner never dismisses a person's or a checker's native change request by itself.
9. P1 counts the distinct heads in the runner's own ledger lines `Factory count: rounds +1 <head>` (track A's T15), as track A's
   parser reads them (a `reset` starts the count again); never GitHub reviews, never the editable state comment, and no counter of its own (below). It uses track A's
   parser, and does not write one.
10. A nameless change request that stands on GitHub is dismissed by the kit when it is an AGENT's, never a person's (below);
    the owner's `accept` records `advisory_accepted:<head>` in the ledger, so that the head is not asked again.
11. `scripts/reviewing/` is a package of its own. The core takes only what decides; reading, words and drawing are in
   packages (rule 5 of CONTRIBUTING; `scripts/sfk/agents.py` is core).

## Terms used by the items

- **Served requirements of a card.** The keys of `f['reqs']` (`flow.facts`; `plan.requirement_signature`, which track A
  moves into a package module and extends with `task:*` keys and a `_v` version key) that match `R-<n>` exactly and whose
  value is neither `retired` nor `gone`. Every other key (`_v`, `task:*`, `name:*`, `depends:*`) is ignored by the served
  set. A card that did not come from a wave file has none.
- **Consumed predecessors of a card.** The task keys of the wave task's `depends`, as `depends:<task key>` entries of the
  signature (a hash of that task's `acceptance` list). P2 adds the entries in the module track A moves the signature
  into, written against it, not against `plan.py`.
- **A predecessor guarantee** is one acceptance line of a consumed predecessor: `<task key>#<k>`, `k` from 1. The task is named as the card's `depends` list names it (its `id`), and `depends:<id>` is the signature entry.
- **Changed files of a card's pull request.** `f['active_files']` (`flow.facts`), which is `[]` today when GitHub gives
  no list (300 files or more, flow.py): P2 makes that case `None`, which means unknown.

## P2: a change request counts only when it names a blocker (F9, KI-78)

### Today

`flow.build_review` sends the card back to the builder when any reviewer account's latest review of the head is `changes`;
the spec branch of `decide` does the same, and so does the plan card's review. `latest_marked` reads only the first line of
a review body for its kind and role; the rest of the body is never read.
[`skills/flow/build-check.md`](../../skills/flow/build-check.md) item 6 says "never send style nits": it is advice. A style
remark marked "changes requested" costs a round and a failure.

### The format

After the first line of a review (`Factory check: <role> …` or `Factory review: <role> …`) a blocker is one line:

`Blocker: <id> <evidence> actual: <what the code does> expected: <what it must do>`

- `<id>` is a served `R-n`, or a consumed `<task>#<k>`. Nothing else is an id.
- `<evidence>` is one of:
  1. `<file>:<line>`: the file is among the pull request's changed files, the line any whole number above 0 (any line
     of the file: it counts as a blocker, a round);
  2. `trace:<check run>`: valid only when that check run exists on this head and its conclusion is **not** `success` (a
     passing check shows no fault); a round. `journey:<public step>` (a step of the card's Reach section) is no blocker: it is
     shown to the owner in the flag of design item 7 and read as advisory;
  3. `<file>:<line>` in a file the pull request does **not** change, with a consumed `<task>#<k>` as the id: an inherited
     defect; **no round for this builder**; in 0.9.2 the card is **held**, never approved, and the owner is told the cause
     ("caused by <task>#<k>, found at <head>"); the automatic linked defect card is 0.9.3. The hold **costs something**: the file
     exists at the head and the line is within its length; the file matches one of that consumed predecessor's `paths`; there is
     one hold for each (head, guarantee); and each hold counts as a verdict for P1 (its ledger line `Factory hold: <head>
     <task>#<k>` is one of the heads P1 counts);
  4. when `changed_files` is `None` (unknown): the blocker **counts** and the card goes back, whatever file it names: the kit
     cannot tell that the file is not among the changed ones, and it fails closed.
- A leading list marker (`- `, `* `) and a lower case label are accepted; CRLF is read. A line inside a quote (`>`) or a
  fenced block is not read, and a fence that never closes covers the rest of the review. At most 20 lines are read; the rest
  are advisory remarks.

### Design

1. **One function decides, in `flow`.** `review_state(reviews, head, carried, kind, served=None, changed=None)` and
   `latest_marked(…, served=None, changed=None)` gain two arguments. With `served` given (`changed` None means the files are not known), a `CHANGES_REQUESTED` review is `changes`
   only when at least one of its blocker lines is valid by the forms above; a review with a valid blocker of form 3 only is
   `inherited`; one with none is the third state `advisory`. With `served` `None` the old reading stays, so the
   callers that do not know the card do not move (a plan card; the merge job). A card with no requirement list (not from
   a wave file) has no ids to check: its `R-n` id is accepted as written, and its evidence and its `actual`/`expected`
   are still required.
2. **`advisory` is never `approved`.** `mergejob.approvers` counts only `approved`, and a standing `CHANGES_REQUESTED`
   blocks GitHub's merge under the kit's own branch protection (mergejob.py, the protection check); the fake in the tests
   does not model that, so no test asserts that such a card "lands". No round is spent.
3. **The reviewer is asked once more.** On a head whose review is `advisory`, `decide` re-runs the same reviewer with the
   sentence "name a valid Blocker line or approve"; its new review of the same head supersedes its change request on GitHub.
   The head is kept in the card's state (`advisory_asked`). A second review with no blocker on that head goes to the owner:
   `D('human', note='… names no blocker …')`.
4. **A nameless change request must not deadlock the merge, and the owner's `accept` must end.** Read as `advisory`, it still
   *stands* on GitHub, and the kit's branch protection (one approval, no outstanding change request) refuses the merge, the
   owner's included. So the kit dismisses the standing change request of an **agent's account only**
   (`dismiss_reviews(n, message, states=('CHANGES_REQUESTED',), who=<that login>)`: track A's T17 makes the call
   approvals-only by default, so the state is named; never without `who`, never a person's): when the re-ask fails (the card
   then goes to the owner) and when the owner accepts the card as it is. A person's native change request is never dismissed
   by the kit; it goes to the authorized reviewer or the owner. The dismissal is one function, `flow.accept_advisory(gh, cfg,
   n, agents)`. **The end state.** `accept` is allowed for this hold (today `runner.release` refuses `accept` unless the park
   is a plan's), and it writes `Factory advisory: accepted <head> <kind>:<account>` to the runner's own ledger (a line with
   no slot is the first reviewer's check), so that the note survives an edited state comment. The two ledger lines of this track
   are read by one small reader, `scripts/reviewing/ledger.py`, which counts nothing. `decide` then treats that head as passed for that reviewer's slot (its check, or its review,
   whichever the nameless request was), so that, with the request dismissed and no review of the head left to count, the card
   goes to its next step (the second reviewer, or the owner's merge wait) and **never asks the same head again**.
5. **One advisory follow-up card for each card.** When `f['advisory']` (the remarks of every reviewer on this head that were
   not blockers, 40 lines at most) is not empty, `decide` returns `advisory=[…]`; the runner opens one issue for the card
   the first time (the factory label and `advisory`, titled `Follow-up on #<n>: suggestions`), keeps its number in the card's
   state (`advisory_card`), and on each later head rewrites its body: a heading for each head, newest first, ten at most. It
   takes no builder until the owner or the plan writes it into a wave. A head already in the body is not written again.
6. **Held, not failed, for an inherited defect.** `decide` returns `D('human', note='caused by <task>#<k>, found at <head>',
   held='inherited')` with no bump; the owner's choices are the card's usual three.
7. **A flag, not a gate: lines outside a changed hunk.** The kit counts the blockers (of form 1) whose line is not inside a
   changed hunk of the pull request's patch and shows the owner "n blockers cite a line the pull request does not change". It
   decides nothing: such a blocker counts as above.
8. **Spec reviews, not plan reviews.** The rule applies to spec reviews with `served` and `changed` from the spec pull
   request. A plan card's review keeps the old reading (ruling 1): it passes no `served` set.
9. **Prompts.** `skills/flow/build-check.md`, `spec-check.md` and `review.md`, and the reviewer prompt in `agents.py`, give
   the format in one place each; a defect no requirement names is said as an advisory remark, and the owner decides whether it
   becomes a requirement. `plan-check.md` keeps its text.

**Reads and limits, said once.** `facts` reads a head's check runs a second time (once for the gates, once for the conclusions a `trace:` is held against), so each card costs one more request each tick. A card with no requirement list (not from a wave file) has no ids to check, so `anyid` accepts any `R-n` for it: its evidence and its `actual`/`expected` are still required. The 20-line limit counts the lines that claim to be a blocker, not prose or blank lines; evidence may be `file:line`, `file:line:col` or `file:line-line`.

**Known limit.** The one ask is recorded when the re-run is decided, before it runs: a re-run that fails to start still uses it, and the
second nameless request then goes to the owner. The owner's `accept` or `drop` ends it.

### What changes, and where (core only where it decides)

| What | Where | Change |
|---|---|---|
| validity of a blocker (forms 1 to 4, ids, the three states), the parser, the 20-line limit, the follow-up card's words and body | package `scripts/reviewing/` | new; called by the core with the facts it holds; returns `blocker`, `inherited` or `advisory` and the remarks |
| `latest_marked`, `review_state` | core, `flow` | two arguments; the call to the package |
| `flow.facts` | core | passes `served`, `changed` (`None` when unknown), the head's check runs with their conclusions, `consumed` and the consumed predecessors' `paths`, the line counts of the files a blocker names; puts `advisory` in the facts; `short_manifest` treats `active_files` `None` as not short (`sorted(None)` raised) |
| `decide` | core | the one re-run, the owner after the second, the inherited hold (one for each head and guarantee, written to the ledger), `advisory_accepted:<head>` read as passed; `advisory=[…]` in the decision |
| `runner` | core | one call that opens or updates the follow-up card; keeps `advisory_card` and `advisory_asked`; the dismissal of an agent's standing request (`who` named, `states=('CHANGES_REQUESTED',)`) when the re-ask fails or the owner accepts; `release` allows `accept` for this hold and writes the ledger line |
| `mergejob.approvers` and the owner path | core | the same two arguments from the card's own facts |
| signature entries `depends:<key>` | track A's package module | one entry for each consumed predecessor |
| page | package (drawn) | the one line, once the follow-up card exists |
| skills | words | `build-check`, `spec-check`, `review`, the reviewer prompt |
| settings | none | on for everyone; there is no way back, by decision |

### Migration for existing projects

None to files. The format is new text in the reviewer prompt, read from the next review. A change request already on a head,
posted in the old style with no blocker line, is read as `advisory` on its next read: the card waiting sent back is released
on the first tick after the upgrade, the reviewer is asked once, and the rounds it used stay counted. The release is said on
the card, and the **release notes carry the line**: "a change request that names no blocker is no longer sent back; the
reviewer is asked once to name one or approve."

### The sibling search

Every place that reads a review's state (`grep -n "review_state\|latest_marked\|question_count\|reviewed_heads"`):
`flow.facts` (three reads), `flow.build_review`, the spec branch of `decide` (the plan branch stays, ruling 1),
`flow.question_count` (it counts list items of a check's change request; after the change it counts valid blockers),
`mergejob.approvers` (and at the owner's path, `kind=''`, the owner's own approval, not read for blockers), `mergejob` at the
question count, `carry.reviewed_heads` and `carry.carried_from` (an approval is carried over a clean merge of main: an `advisory`
review is not an approval and carries nothing; a valid blocker never carries), `runner.carry_reader`. The prompts: the three
skills and `agents.py`. The page and the report show `reviews` as words: the page gains the one line.

### Acceptance tests (in the test file)

- One passing control for each valid form: a requirement with file and line (any line, also one in an untouched region), a
  trace whose check did not succeed, a predecessor guarantee the card consumes, unknown changed files; also the parser (bullet,
  lower case, CRLF), an approval lands, the merge job never counts a change request as an approval, the runner dismisses
  nothing.
- Negative: style remarks with no blocker line are not sent back and are not an approval, the same reviewer is run once more
  ("name a valid Blocker line or approve"), a second goes to the owner, the remarks are kept as advisory, a blocker with no
  `actual`/`expected` is not one.
- Adversarial: an invented id, an active id the card does not serve, a retired or gone id, a signature key
  (`_v`, `task:goal`, `name:x`, `depends:A`) as an id, a file the pull request does not change (no predecessor), line 0 and a
  line that is not a number, a trace that does not exist on the head or that succeeded, a journey (advisory, flagged), loud words without an id, a blocker inside a
  quote or an unclosed fence, the 21st line, a predecessor the card does not consume.
- A nameless change request does not deadlock the merge: with protection set in the fake (`gh.prot`: one approval, no
  outstanding change request), the agent's standing request is dismissed when the owner accepts, so nothing of the agent's
  stands as a change request; a person's change request is never dismissed.
- After `accept` the card goes on and the same head is never asked again (the ledger line, `accept` allowed for the hold).
- The inherited defect is held and the owner told, with no round and never approved; it costs something: an invented file, a
  file outside the predecessor's `paths`, a line past the file's end, and a repeat for the same (head, guarantee) are refused or
  not counted twice; an unchanged file with no consumed predecessor is no blocker; the merge job and the runner read one review one way (`review_state(…, served=, changed=)` and
  `mergejob.approvers`).
- Still to write when built: the count of blockers outside a changed hunk (the fake gives no patch); the same for a spec review; a plan review keeps the old reading (a control); the follow-up card
  is opened once and its body gains one head's heading however often the tick runs; a 300-file pull request's blocker
  counts and does not crash `short_manifest`; the release of a card sent back in the old style; a person's change request is never dismissed by the runner when
  a review run fails.

## P1: the rejected heads of a task, counted into the limit it already has

**Built, and not as first designed.** The first design added a setting, `review_verdicts_max`, and a park of its own. The
owner's ruling replaced it: **there is no second setting**. Track A's T11 and T15 gave a review round the identity of its
head: the runner writes `Factory count: rounds +1 <head>` (`spec_rounds` for the spec side) once for each rejected head, before
the run that answers it, and `brief.rounds.heads(comments, runner_login)` reads the distinct heads back. Because `rounds` is
now the count of distinct rejected heads, `max_review_rounds` already is the limit of verdicts: the card may go back to its
author while its rounds are below `max_review_rounds` plus what the owner's `more` and the other family's one run add, so
**the total number of verdicts is `max_review_rounds` plus one** (1 is a strict two, 2 is the manual's three, the default 3 is
four). Track A documents that in the settings page.

What P1 adds is the one thing that was not a round: **a P2 hold is a verdict**. When a review's blocker is an inherited
defect, the card is held, no attempt of the builder is used, and the head is counted as one rejected head for its side: the
decision carries `bump` (`rounds`, or `spec_rounds` on the spec side) and `verdict_head`, and the runner writes the same
head-keyed round line it writes for any rejected head. It is written **once for each head**: a head the ledger already holds
(rejected by a review before, or held already) adds nothing, so two reviewers, a repeated tick or a restart count one. It uses
track A's parser (`brief.rounds.heads`, read into the facts as `round_heads`, and `brief.rounds.line`) and keeps no counter of its
own; the hold's own ledger line (`Factory hold: <head> <guarantee>`) stays what says which defect it was.

The count is for each side, as `rounds` is. A hold on the third head of a card whose limit is three is the third verdict: the
next decision, when the owner's `accept` brings the card back to its stage, finds `rounds` at the limit and takes the card up
the old ladder (the re-cut, the other family's one run, then the park). Off means unchanged: a project whose cards never
hold gets nothing new, and there is no setting to turn on.

Core: the two lines in `facts` and `unnamed` that make the bump and the head, and one word in the runner's rise loop. No
package line; the sibling search is `out_of_attempts` and `SIDES`, which are not changed.

## P3a: the goal contract of a plan

### Today

`plan.check` (plan.py) reads the requirement file for open questions and the PRD for requirements, sections and the later list.
An empty requirement file, with the template placeholders removed, passes. `queue.plan_in_use_problems` (queue.py) runs
`plan.check` on main on every pass, and a problem in a `.md` file opens no card: a check that newly refuses a plan stops the
whole queue of a project at upgrade.

### Design

1. **Section.** The requirement file holds `## Goal contract` with list lines `- <Label>: <words>`: `Prohibited outcome` (what
   must never happen), `Environment` (where it runs, in a phrase), `Final observer` (who or what judges the result) and
   `Deciding observation` (what the final observer sees that decides pass or fail). `Number` is optional; when it is present it
   holds a digit, and there is no vocabulary of units.
2. **Where and when it is asked.** `goal_contract_problems` is asked **only** at `plan open`, `plan check` and the plan card's
   gate (they pass `contract=True` to `plan.check`), never in the queue's pass (`queue.plan_in_use_problems` calls `plan.check`
   without it): a check that newly refuses a plan there would open no card for a project whose waves are on main and whose
   cards are open but unmerged (`started` means a build has landed, not that cards exist). At those three entries it applies when
   no build has landed (`started` is False, plan.py) **or** when the requirement file already holds `## Goal contract` (the
   owner's opt-in: a plan that adds the heading is held to all its lines). A new plan is asked when it is opened; a project
   with a landed build and no section is not asked.
3. **Read from main, so that it counts only when approved.** The requirement file is a plan file: a change to it lands only
   through a plan pull request the owner approved. The check reads the contract from main (`ref`), and the gate of a plan
   change reads it from the change; a contract in the working copy that has not gone through the owner's approval counts for
   nothing, and a contract in the PRD or inside a fenced block is none.
4. **One plain sentence.** The refusal says: "Add a \"## Goal contract\" section to docs/plan/requirement.md with four lines:
   Prohibited outcome, Environment, Final observer and Deciding observation." `plan check` then lists what is missing, , and the message for a plan being opened names the heading and the lines to fill. A goal
   with no deciding observation is a request for clarification (the audit's rule), not a refusal of the project: an existing
   project migrates on purpose, by writing the section.
5. **Empty is empty.** A 0-byte, whitespace-only or heading-only requirement file is refused for a new project; a placeholder
   (`<...>`, `TBD`, `none`, `n/a`, `-`) is no value.
6. **Template and skills.** `templates/plan/requirement.md` carries the section with placeholders that fail until filled in;
   `skills/flow/plan-intake.md` is reworded, not lengthened: it is at its limit of 67 lines and 200 columns, and its pinned
   phrases stay. The same edit carries the audit's guidance line (S-1: name the real caller, the affected state and the observer
   for a runtime claim). The build runs `test_flow_skills`, `test_w22_fs_34`, `test_w22_publish_round` and `test_w22_pages_owed`.

### What changes, and where

Core (about 18 lines): in `plan.check` the `contract` argument, the `started` and opt-in condition and one call that adds what the reader returns,
reusing `plan.section` (plan.py). Package: `scripts/planning/goalcontract.py` (the reader outside fences, the placeholders, the
digit test, the sentences), the template, the skill lines, `docs/COMMANDS.md`'s plan-check paragraph and the first-hour guide.

### Migration for existing projects

None for a project with a landed build and no section: it is not asked. A project that has not built yet is asked when its plan
is opened, checked or reaches its card's gate, with the one sentence; its queue pass is never refused for it. A project that writes the section is held to all its lines. Test fixtures: eighteen test
files import `test_plan` and eleven use `tp.REQUIREMENT`; the build adds the section to the shared fixtures (`tests/test_plan.py`'s
`REQUIREMENT`, the plan builders of the first-day walks `firstday_days.tiny_plan` and `shop_plan`) in the same change, and checks
each file that imports it.

### The sibling search

`plan.check` is called by `plan open`, `plan check`, the plan card's gate, the first-hour walks and **`queue.plan_in_use_problems`**
(every pass, on main, memoized by the commit and the settings): the last never asks (`contract` is off by default), which is why
a project with waves on main and open cards keeps its cards. The requirement file is also
read by `plan.open_questions` and the wave and requirement coverage functions: the section is neither an open question nor a
requirement line, so they skip it (a line `- Prohibited outcome:` does not match the `R-<n>` pattern).

### Acceptance tests

Controls: a plan with no contract passes today; a main with a landed build and no contract is asked nothing; a complete contract
with no number passes; the template does not carry the section yet. Marked: a new project with no landed build is refused in the one
sentence when its plan is checked (`contract=True`); an empty, whitespace-only and heading-only file is refused; each required line is needed and `Number` is not; a number that
is present holds a digit; an empty or placeholder line does not count; a contract in the PRD or in a fence is none; a plan that adds
the heading is held to all its lines even with a landed build; the template carries the section. A control that stays after the build: the queue's pass
on a main with waves and no landed build and no contract gives no contract problem, so its cards open.

## P3a-readback: moved to 0.9.3, and one line in 0.9.2

As designed first, the builder passes the read-back by copying the manifest back (goal, paths and consumers equal to the
manifest prove nothing). For 0.9.2 there is one line in `skills/flow/build.md` (zero core lines): "if an assumption blocks you,
stop and name it on the card before writing code". Its test is marked `P3a-readback`.

The sketch for 0.9.3, cut to what carries information: a `readback` run that lists the **assumptions** the builder makes, each
`BLOCKING:` when the build cannot go on without an answer; a blocking assumption stops the card for a person, who answers on the
card. The **runner** posts the comment as the run's output (a ledger line `Factory attempt: readback`), not the builder account by
hand, so a builder cannot write its own pass. The goal, paths and consumers equality checks are dropped: they check a copy. What
it checks: that the assumptions were listed and that none blocks. What it does not check: that the builder understood the task,
or that the list is complete. Where the builder's login is also another role's (one account for two roles), the runner's ledger
line, not the login, says which run it was, and a read-back is never accepted from an account that also reviews. An owner setting
`readback: off`, default on, is the only opt-out (the manifest cannot turn it off).

## Order, size and the freeze

Order: track A first (T11, T15, T17 and the signature module), then P2, then P1 (it reads T11's `rounds`), and P3a at any time
(it needs only the fixtures). P2 and P1 touch `flow.py`, `runner.py` and `mergejob.py` and are not built in parallel by two
builders.

### Where the lines go (CONTRIBUTING rule 5: the core decides; packages read, word and draw)

| Item | In the core (decides) | Lines | In a package (reads, words, draws) | Lines |
|---|---|---|---|---|
| P2 | the two arguments and the call in `latest_marked` / `review_state`; `facts` passes the sets; `decide`'s re-run, owner and hold; the runner's one call to open or update the follow-up card; `mergejob` passes the same sets; the dismissal of an agent's standing request, `who` named; `accept` for the hold and its ledger line; the hold's costs; `short_manifest` for an unknown list | 85 | `scripts/reviewing/`: the parser, the judge of the four forms and the three states, the follow-up card's title and body, the page line; the skills and the reviewer prompt; `depends:` entries in track A's signature module | 230 |
| P1 | the hold's bump and head in `unnamed`, the head line read into the facts, one word in the runner's rise loop | 6 | none | 0 |
| P3a | `started` and opt-in condition and one call in `plan.check`, reusing `plan.section` | 18 | `scripts/planning/goalcontract.py`; the template; the skill lines (a rewording of `plan-intake`); the docs | 90 |
| Total | | about 110 | | about 350 |

The core estimate is the one the coordinator asked for: it falls from about 270 to about 110 with the read-back moved out and the
parser and the judge in the package. Each upload names the line it removes in the core beside each line it adds. The package
`scripts/reviewing/` needs its own decision line in CONTRIBUTING rule 5 and a line in `docs/MODULES.md`.

### Not decided here, for the build

The state key that marks a held inherited card (`held`); whether `trace:` names are matched against check names only or also
against acceptance test names the spec lists (the design says both exist on the head); the exact wording of the owner's three
sentences. None changes what is tested.
