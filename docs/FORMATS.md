# Formats

> **Kilburn**: From functional spec to finished software.

**What this page is.** It gets you every file and mark Kilburn reads or writes: the files on `main`, the marks on cards and the page issue, the statuses, the owner's records and the page's data.

**Who it is for.** The engineer or tool that reads or writes them.

**How to find a thing.** Find the thing in the contents by group; each entry says who writes it, who is believed for it, and shows an example.

## Contents

- [The rule behind "who is believed"](#the-rule-behind-who-is-believed)
- [The task manifest and its contract](#the-task-manifest-and-its-contract)
- [The plan files](#the-plan-files)
- [The card](#the-card)
- [The notes about the code](#the-notes-about-the-code)
- [Statuses](#statuses)
- [Approval and decision records](#approval-and-decision-records)
- [The page: `page.json` and the page issue](#the-page-pagejson-and-the-page-issue)
- [A server recipe](#a-server-recipe)
- [The as-is record of an adopted project](#the-as-is-record-of-an-adopted-project)
- [The hand-over of a conversation](#the-hand-over-of-a-conversation)
- [The hand-over file of one fixed name](#the-hand-over-file-of-one-fixed-name)
- [The old task list read as evidence](#the-old-task-list-read-as-evidence)
- [The heartbeat and the other marks on the page issue](#the-heartbeat-and-the-other-marks-on-the-page-issue)

Everything another tool, or a curious engineer, could read or write: the files the factory keeps on `main`, the marks
it leaves on cards and the page issue, the statuses it posts, the owner's records and the page's data. For each:
who writes it, who is believed for it, and an example from a real run.

The test `tests/test_formats_doc.py` holds this page to the code. Names that the code defines (fields, labels, status
contexts, record values, mark names) are compared with the code; every example is run through the code's own checker
or, for the examples of a run, compared with what the code makes. A name added in the code and missing here fails the
test.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

## The rule behind "who is believed"

The factory does not trust a file or a comment because of what it says. Each thing is taken from `main`, or from the
factory's own accounts (named per thing below), and never from an agent.

| Thing | Where it lives | Written by | Believed only when it comes from |
|---|---|---|---|
| Settings and rules | `.factory/config.json` on `main` | the owner, through a pull request | `main`, for the keys that judge a change (the "from main" ones in [SETTINGS.md](SETTINGS.md)) and `page_issue`; accounts and the settings of one computer come from that computer's copy |
| Task manifest, contract, plan, wave files | `main` | a spec pull request (landed on the reviews its risk asks for; a small or urgent one needs none) or a plan pull request (landed on the owner's approval) | `main` |
| What has landed | the `Task:` line of a commit on `main` | the merge job (or the person who merges) | a first-parent commit on `main` |
| A card's state | one comment on the card | the runner | the runner's own account |
| A status on a commit | GitHub commit status | the runner or the checks machine, by context | the accounts that make that context (below) |
| An approval or a decision | a record in the approval store (with `approval_source: records`, which set-up writes; with the default `review`, an owner's GitHub review counts instead) | the owner (the page's button, or `approve-local`) | the store, for a name in `owners` or `approval_accounts`, on the exact version the page waits on |
| The page's facts | `page.json` and the page issue | the runner and the checks machine | nobody: each pass recomputes and overwrites the page, and nothing reads it back as fact |
| Heartbeat, daily summary, cut-over, findings | a mark on the page issue | the heartbeat and the summary by the one login that makes them; the cut-over and the findings by either factory account | the heartbeat and the summary: that login only; the cut-over and the findings: either factory account |

---

## The task manifest and its contract

A task's rules live on `main` in `docs/tasks/<id>/task.json`, beside `docs/tasks/<id>/contract.md`. The spec pull
request writes both; the merge job reads them from `main` only. `factory task-lint` checks them.

**Who writes it.** The spec writer (an agent) writes it in a spec pull request. **Who is believed.** Only the copy on
`main`, after the spec landed. A change cannot edit the manifest that judges it.

| Field | Kind | Required | Meaning |
|---|---|---|---|
| `id` | text | yes | The task's id. Letters, digits, `.`, `_` or `-`; it must equal the folder's name. The endings `.s`, `.0`, `.r`, `.p` and `.l` are reserved (a spec, an interface, a re-cut, a plan and a lessons change). |
| `kind` | text | yes | One of `spec`, `interface`, `behaviour`, `fix`. |
| `paths` | list of text | yes | The files the task may change (globs). Relative to the repository, never `..`. |
| `accept` | text | yes | The command that proves the task. It runs when the task is graded, and on every later grade. |
| `parent` | text | no | The id of the task this one belongs to. Not itself. |
| `risk` | list of text | no | Risk labels the task carries. A non-empty list makes the contract carry the risky sections. |
| `depends` | list of text | no | Ids of tasks that must have landed first. Not itself. |
| `retires` | list of text | no | Landed acceptance tests it retires, by path (a re-cut, or a task for a changed requirement). |
| `stubs` | list of text | no | In a compiled language, the files of the smallest stub the spec lands so that its tests compile and fail by running: signatures and one statement that throws. The build must replace each. A test may name exactly these classes of the code its build writes. |
| `wave_task` | text | no | The wave task it serves, `<wave>/<id>`, so a changed requirement finds it. |
| `full_area` | yes/no | no | The task needs the whole project in its work area, not the part a very large project gives it. |
| `data_change` | yes/no | no | The task changes data, so a failed release range is not rolled back by itself. |

Any other field is refused. The kinds above and the ending rule are the code's: `tasks.KINDS`, `tasks.FIELDS`,
`tasks.REQUIRED`, `tasks.RESERVED`.

```json
{
  "id": "12",
  "kind": "behaviour",
  "paths": ["src/greeting.py", "tests/acceptance/12/**"],
  "accept": "python3 -m unittest tests.acceptance.test_greeting",
  "depends": ["11"],
  "wave_task": "wave-1/greeting"
}
```

**A spec's `paths` and the plan.** A spec's `paths` must lie inside the paths of the plan task it serves (its `wave_task`), the
paths the owner approved: a spec or re-cut that names a path outside them, and the build of a spec that already landed so, is
refused with "the owner approved only the plan task's paths: change the plan to widen it". A card with no plan task is
not held to this. The design lists **Changes** and **Adds** must name only files under the manifest's `paths`
(**Follows** may name any file).

The contract is a Markdown file that must not be empty. A risky task (the card's risk label, or a manifest `risk`)
fills three sections with a heading each: **Who can use it**, **What could go wrong**, **How it is undone**
(`tasks.RISKY_SECTIONS`).

**The design part.** A contract carries a section headed **Design** that says what the task touches, in five lists,
each a sub-heading with one name per line, `- <path>` or `- <path>::<symbol>` (the symbol as `factory map show <path>`
prints it): **Changes** (what exists and will change), **Adds** (what is new), **Follows** (the existing code the task
copies as its example), **Data** (what changes shape) and **Tests** (where its tests live). Write `- none` for an
empty list. Changes and Follows name code that is on `main`; Adds and Tests may name what does not exist yet. When the code map is in use, the merge job refuses a spec whose Changes or Follows name is not on `main`, and names the nearest real one. Nothing
else may stand under the heading: the merge job refuses prose, or a sub-heading that is not one of the five. Each list
holds at most `design_lines` names (ten) and the whole part four times that. The part is required when the task names
a path that matches a file already on `main` (a task that adds only new files, as in a new project, needs none). The
setting `spec_design` (`on` by default) switches the check off for a project that does not want it.

**Landed work.** A task is landed when a first-parent commit on `main` has the line `Task: <id>` alone on a line. A
line `Reverts: <id>` takes a task out of the landed set. Nothing else, no note and no file, makes a task landed.

---

## The plan files

Three kinds of file, all on `main` once approved. `factory plan check` reports every problem as `file:line: what is
wrong`.

- `docs/plan/requirement.md`: the requirement in the owner's words, the decisions made, the open questions. A plan
  with an open question is refused.
- `docs/program/PRD.md`: the Master PRD. Each requirement is one line that starts with its id, `R-<n>` (or the
  project's own `id_pattern`), inside the marked section. An id is retired, never deleted: its line stays, marked
  `(retired)`.
- `docs/plan/wave-<n>.json`: one file per wave, below.
- `docs/plan/functional/<name>.md`: a functional specification in the language of the business, kept as it was given.
  `factory plan ids <file>` splits it into units (one list item, one paragraph, or one row of a table with a header and a
  rule line, under a heading; a fenced block belongs to the unit before it) and gives each a
  requirement id and a line in the Master PRD, `- R-7: <the unit's words> (spec: <file> > <heading path> #<place>)`,
  and keeps what it made in `<name>.ids.json` beside it: the id, the place and a short hash of the words. A second run
  gives the same ids. A unit whose words changed keeps its id (its Master PRD line changes, which is what marks the
  requirement as changed); the same words at a new place keep theirs; a unit that is gone is marked `(retired)` and
  its id is not given again. A part that cannot be placed (a fenced block with nothing before it) is named by
  `plan ids`, and `factory plan check` refuses the document until `<name>.not-requirements.json` beside it says, with a
  reason, that the part is not a requirement. `factory plan check` also refuses a document changed since its ids were
  made.

**Who writes it.** The planning side (an agent), through a plan pull request. **Who is believed.** `main`, after the
owner approved that exact version on the page.

A wave file is a JSON object:

| Key | Kind | Required | Meaning |
|---|---|---|---|
| `requirements` | list of text | yes | The requirement ids the wave must cover. Each must be served by a task. |
| `tasks` | list of objects | yes | The tasks, in the order the queue opens them. At most `wave_size`. |
| `wave` | number | no | The wave's number. |
| `area` | text | no | A folder; on an adopted project, every task's paths must be inside it. |
| `limits` | object | after the first wave | `new_files` and `new_packages`, whole numbers: what the wave may add. |
| `measure` | object | after the first wave | `name`, the `command` that prints it and the `target`: the number the wave should move. |
| `carried` | list of text | no | Tasks of the previous wave left open on purpose; they close that wave. |
| `goal_check` | object | no | The independent check of the wave's goal on the delivered version: `journey` (a command that prints one `label: ok` or `label: FAIL` line for each observation of the goal's journey), `control` (a command that runs the same observer against a version made deliberately wrong, so that it prints at least one `FAIL`), `expects` (how many distinct observations the journey must print) and, optionally, `environment` (`checkout`, the default, or an environment the project has a step or a service for). The commands are main's. The result is `verified`, `failed` or `awaiting evidence`, shown beside the wave's closing and beside the measure's own verdict, never in place of either, and said plainly when the two disagree. The check is as independent as its journey and control files: a plan check refuses a `goal_check` that is written and not valid (a missing `journey` or `control`, or an `expects` that is not a whole number above zero), because the reader would otherwise treat it as no check; it refuses a task that lists a file the journey or control names (paths are compared after tidying `./`, `..` and case), and it cannot see a file the command runs by another name (`cd`, `make`, `npm run`, `python -m`, a folder, a variable), which it says in a note; it does not stop delivered code that prints the passing lines itself and ends the process (the control puts a fault into the observed code, which that code does not see, so it is not seen wrong and the goal fails; hostile code that detects the control is not stopped, the same limit as the second run of the tests). |

A task in `tasks`:

| Key | Kind | Required | Meaning |
|---|---|---|---|
| `id` | text | yes | The task's id; unique in the project. |
| `title` | text | yes | The card's title. |
| `goal` | text | yes | What the task is for, in product words. |
| `acceptance` | list of text | yes | One to seven lines: how anyone can tell it works. |
| `paths` | list of text | yes | The files it may change. Never empty. |
| `requirements` | list of text | yes | The requirement ids it serves. Not a retired or an unknown id. |
| `must_not` | text | yes | What it must not change. |
| `undo` | text | yes | How it is undone. |
| `size` | number | yes | The predicted changed lines, at most `task_lines_max`. |
| `creates` | list of text | no | Paths in `paths` that do not exist yet and that the task will create, wherever they are: a task may make a folder. With the code map in use, a path that matches no file is refused unless it is listed here; the note names the folder that exists and each new folder the path makes, and a new folder whose name looks like one beside it (a typo) is refused unless the folder itself, `src/new/`, is listed too. The map is in use on an adopted project, and on a new one once `main` holds source code the reader reads (a README, a Dockerfile or shell scripts alone do not count), so once code has landed, a later wave lists every file it adds here; until then a path that names no file is accepted. |
| `risk` | list of text | no | Risk labels from `risk_labels`. |
| `depends` | list of text | no | Ids of tasks that must land first. No cycle, no unknown id. |
| `replaces` | text | no | The key (`wave-name/id`, as `wave-1/a`) of the task this one replaces or continues, so a goal that is tried again can be told from tasks that are only alike. It may name a task that is no longer in the plan if a card for it was opened. No cycle, no chain of more than ten; the plan check notes a link whose two tasks serve no requirement in common. It does not change what the queue opens today. |
| `reach` | object | no | `{"areas": [...], "unchanged_because": "..."}`: asked for when files in other areas import the files the task changes (the plan check's note names those areas, beside the task's own claim); the reviewer checks it against the list the factory computes. |

```json
{
  "wave": 1,
  "requirements": ["R-1"],
  "tasks": [
    {
      "id": "greeting",
      "title": "Say hello",
      "goal": "A visitor sees a greeting on the home page.",
      "acceptance": ["The home page shows the text Hello."],
      "paths": ["src/greeting.py"],
      "requirements": ["R-1"],
      "must_not": "The sign-in page.",
      "undo": "Revert the pull request.",
      "size": 40
    }
  ]
}
```

The queue opens a card from each task, with a line `Wave task: <wave>/<id>`; see [the card](#the-card).

---

## The card

A card is a GitHub issue. Card `#n` is task `n`. It is opened by the queue (from a wave task), by `factory plan open` (the card of a plan), by a person, or by the checks machine for a red `main` or a rolled-back release.

**Labels.** Set-up and `factory init --labels` make `factory`, `factory-page`, the seven stage labels and `decision`, and one label per risk label. GitHub creates `plan` and `lessons` the first time `plan open` uses them.

| Label | Who sets it | Meaning |
|---|---|---|
| `factory` (the setting `label`) | the queue, or a person | The factory's card. Without it the runner does not look at the issue. |
| `stage/intake`, `stage/spec`, `stage/build`, `stage/gate`, `stage/review`, `stage/human`, `stage/done` | the runner | Where the card is. One at a time; a card with two is held. A card with none is at intake. |
| `risk/security`, `risk/database`, `risk/access`, `risk/ci`, `risk/spend`, `risk/infra` (the setting `risk_labels`) | a person, or the queue from the wave task's `risk` | Makes the card risky; what it needs is the setting `risk_policy`. |
| `plan`, `lessons` | the runner | The card of a plan, or a lessons, pull request. |
| `decision` | a person | A design choice that blocks a build. |
| `dropped` | the runner | The card was dropped by a person's choice; cards that need it say so. |
| `factory-page` | set-up | The page issue. |

**The body.** Two sections are required (only a `## Goal` or `## Acceptance` heading counts, capitals aside), `## Goal` and `## Acceptance`; at intake the card is held with a plain
message when one is missing or empty. The queue writes, after them, `Paths it may change: <paths>` and the line `Wave task: <key>`; a card of a task with `replaces` also has `Goal root: <key>`, the first task of its goal, so a goal is still one after tasks are taken out of the plan.
Text from a wave file is made safe before it goes in: a line that would act as one of the factory's own marks gets a
leading quote mark. A section that a person with write access supplies in a reply to a held card reaches the builder but not yet the review roles, so put the Goal and the Acceptance in the card body itself ([KI-70](KNOWN-ISSUES.md)).

**The state comment.** One comment by the runner, edited in place:

```
Factory state (kept by the runner; edits by anyone else are ignored).
<!-- factory-state {"fails": 0, "ledger": 1, "offered": true, "parked": "spec", "parked_from": "spec", "rounds": 0, "spec_fails": 1, "spec_rounds": 0, "updated": "2026-11-26T00:00:00Z"} -->
```

The keys the runner keeps: the counters `fails`, `rounds`, `more`, `spec_fails`, `spec_rounds`, `spec_more` (attempts
and review rounds, build and spec side); `ledger` (the counters are never read below what the runner's own history of
`Factory count:` comments says, so editing a number changes nothing); `parked`, `parked_from`, `parked_why` (the side,
the stage and the reason a card waits for a person); `wait_why`, `wait_since`, `wait_until`, `side_wait`, `net_waits`
(a named wait); `plan_rounds`, `plan_tree`, `plan_accepted`, `plan_verdict` (a plan card); `releases` (what a person
chose); `tried` (for each side, `spec` or `build`, the lines of the last `3` failed attempts, a repeat of the previous line not added, each put through the page's safe filter and cut at `160` characters; the next attempt is told them); `updated`. **Who is believed.** The runner's account only. A comment by anyone else is ignored, and a state
comment that was edited by someone else, or lost a part, holds the card until a person chooses.

**Other marks in comments and pull requests.**

| Mark | Where | Written by | Believed for |
|---|---|---|---|
| `Task: <id>` | a commit message on `main`, a pull request body | the builder; the merge job on landing | the pull request's task; landed work (on `main` only) |
| `Part of #<n>` | the build pull request body | the builder | nothing by itself: the branch `task/<n>` binds the pull request to the card, and the runner closes the card when the build lands |
| `Unproven: <text>` | the build pull request body | the builder | nothing as a result: the merge job refuses a build without one, and the page shows it as a claim |
| `Factory check: <role>[ family=<family>]` | the first line of a review | a checker, as the reviewer account | a check of the exact head it names, or of an earlier head whose approval carries to it |
| `Factory review: <role>[ family=<family>]` | the first line of a review | a reviewer | a review of the exact head it names, or of an earlier head whose approval carries to it |
| `Factory count: <counter> +<n>` | a card comment | the runner | the attempt history behind `ledger` |
| `Factory use: <family> <tokens> tokens <minutes> min` | a card comment | the runner, after each agent run | a model family's use in the last day, added up for `day_limit_tokens` and `day_limit_minutes` (the tokens are the ones the tool reported; none are counted when it reported none) |
| `Notes: <fact> (files <paths>; commit <sha12>)` | the build or spec pull request body, at most `3` | the builder or the spec writer | a note proposed for the notes file (below); the merge job refuses a line that is not in this form or whose commit or files are not there |
| `Notes batch: <n>` | the body of a card that asks the owner to approve notes | the runner | that `n` notes about the code are waiting for the owner |
| `<!-- factory-code-notes <head> -->` | a comment on the pull request, once for each head | the checks machine | the `Notes:` lines the grade checked for that head: the reviewer is given them, and the proposal is built from them |
| `<!-- factory-plan-notes <head> -->` | a comment on the plan pull request, once for each head | the checks machine | what the plan check found in the plan (the folders it makes, the code it covers); it decides nothing |
| `<!-- factory-opened <n> -->` | a card comment | the runner | the pull request a card opened |
| `<!-- factory-choice <value> <hash> -->` | a card comment | the checks machine | the owner's choice on a parked card |
| `<!-- factory-refused <value> <hash> -->` | a card comment | the runner | a choice the card could not take, with the reason |
| `<!-- factory-machine-card <key> -->` | a card comment (the body says `Opened by the machine: <key>`) | the checks machine | the checks machine's own card for a red `main` or a rolled-back release |
| `FACTORY TRUST` | first line of a comment | a person with write access | clears a card's outside or agent writers, so that agents may read it (which cards count on an adopted project is `trusted_cards`). On a linked defect card it does not count from the account the runner works under: in a project with one account the card can only be accepted as a risk or dropped, and to trust it a second account with write access comments |
| `RECUT: right as written - <why>` | a comment | the re-cutting agent | the re-cut's answer after the build attempts ran out; read only from the builder account |

An agent's own words about its work are never evidence. Only GitHub's state, the checks and `main` are.

---

## The notes about the code

What a card learned about some files can be kept for the cards after it, as lines in `.factory/notes.md` on `main`. A
change to this file is a change of the lessons kind: it touches this file or the lessons file, never both, and it lands
with the owner's approval, like lessons.

```
- The retry waits 30 seconds, not 3. (card #12; files src/retry.py, src/queue.py; commit 0123456789ab)
```

One note per line: `- <fact> (card #<n>; files <path>[, <path>...]; commit <sha12>)`. The fact is at most `160`
characters; other lines (blank, headings) are ignored. At most `20` notes are kept for one two-level path prefix (the
first two parts of the first file's path) and `200` lines in all; the oldest are dropped first when a change is
proposed.

**Who writes it.** A builder or a spec writer proposes a note as a `Notes:` line in its pull request body (at most
`3`); the checks machine's grade records the lines it checked, in a comment on the pull request for that head (below), and
after the card lands the notes are proposed together as one change built from the recorded lines of the head that
landed, never from the body, so a line added to the body after the grade changes nothing; and a card that asks the owner to approve
them carries `Notes batch: <n>` in its body. **Who is believed.** `main` only. Whether a note is stale is decided when an agent
reads it, by the contents of its files in git (the file at the note's commit against the file on `main`), never by a date:
different means it is given to the agent marked "(may be out of date)"; gone from `main` means it is left out of the
prompt and dropped from the next proposal.
A note reaches an agent only inside the untrusted block of its prompt, and only for a task whose paths its files fall under. The merge job refuses a `Notes:` line that is not in the form, names a commit that is not in the pull request's
history or a file that is not there at that commit, or holds what the leak scan holds back.

---

## Statuses

The runner and the checks machine post commit statuses. A status counts only from an account the factory trusts for it: the gates from the runner (or, with `checks_on: machine`, the landing account), the rest from the factory's own accounts and, for the checks a project requires, from `status_creators`. A status from a builder, a reviewer or a stranger is ignored, whatever its name.

| Context | Made by | On | States | Meaning |
|---|---|---|---|---|
| `factory/scan` | the runner (the checks machine with `checks_on: machine`) | a change's head | `success`, `failure` | The added lines hold no secret or private detail. |
| `factory/test` | the runner (the checks machine with `checks_on: machine`) | a change's head | `pending`, `success`, `failure` | The tests, and the `accept` of every landed task and of this one, pass on that exact version. In `merge_mode: job` the runner posts `success` ("graded by the merge job") without running anything: the grade is `factory/grader`. |
| `factory/grader` | the checks machine | a change's head | `pending`, `success`, `failure` | The merge job's grade of the change on its exact head. `pending` is "not run". |
| `factory/review` | the checks machine | a change's head | `pending`, `success` | The approvals the risk table asks for. A `pending` for missing approvals starts with `need=` and the kinds still missing (`one`, `two`, `owner`). |
| `factory/merge` | the checks machine | a change's head | `pending`, `failure` | Why it has not landed: waiting for a person to merge, held for the cut-over, handed to the old queue, or GitHub refused the merge. |
| `factory/unstable` | the checks machine | a change's head | `success` | A grade failed once and passed on the second run: the change landed, with the doubt written down. |
| `factory/observe` | the checks machine | a change's head | `success`, `failure` | On an adopted project under `adoption: observe`: what the grade would have said. It blocks nothing. |
| `factory/main` | the checks machine (the runner when `checks_on` is `runner`) | a commit on `main` | `pending`, `success`, `failure` | `main` was tested alone, once per version; a first failure is tried once more before `main` counts as red. A red `main` fails no change. |
| `factory/full` | the checks machine | the tip of `main` | `pending`, `success`, `failure` | The full run: every gate and every landed acceptance command, made on a schedule (`full_run_hours`) when a grade runs only what a change reaches, and before a release. A release waits for a `success` on its exact commit. |
| `factory/staging` | the checks machine | a commit on `main` | `success`, `failure` | Staging ran and `verify_cmd` passed (`verified`) or did not (`failed`). |
| `factory/production` | the checks machine | a commit on `main` | `pending`, `success`, `failure` | A release: under way, `released` or `kept`, `failed`, `needs a choice`, or `rolled back`. |

A description is cut at 140 characters; `factory/review` puts the machine-readable `need=` first so a cut never loses
it. A missing result is a failure: results are `passed`, `failed` or `not run`. The names of the contexts are the
code's; `factory/setup` is not one: it is the branch set-up and the cut-over open their pull request on.

---

## Approval and decision records

An approval is not a comment or a check. It is one small JSON file in the approval store, for one item at one exact
version.

| Field | Kind | Meaning |
|---|---|---|
| `item` | text | What is decided, as `<kind>/<id>`: `card/12`, `card/12.s`, `plan/<pull request>`, `lessons/<pull request>`, `settings/<pull request>`, `inbox/<issue>/<proposal hash>`, `infra/<pull request>/<plan hash>`, `infra/<pull request>/<plan hash>/data`, `release/<version>/<count>`, `halt/team`, `halt/lander`, `control/<scope>`, `hold/<card>`, `goal/<card>` (the newest card of a goal whose replans are used up), `finding/...`, `merged/...`, `main/...`, `batch/plain`. |
| `version` | text | The exact version it is for: the head of the pull request, or the version the page names. A record for any other version is ignored. |
| `value` | text | The answer: `approve`, `hold`, `drop`, `simpler`, `more`, `retry`, `accept`, `restore`, `promote`, `reopen`, `handled` or `retest`; for a `control/<scope>` item (the owner's standing orders) `pause`, `resume`, `first`, `other`, `auto`, `takeover`, `halt` or, to set how many agents run at once, `max-1`, `max-2`, `max-3`, `max-4`, `max-5`, `max-6`, `max-7`, `max-8`, `max-9`, `max-10`, `max-11`, `max-12`, `max-13`, `max-14`, `max-15`, `max-16`, `max-17`, `max-18`, `max-19`, `max-20`, `max-21`, `max-22`, `max-23`, `max-24`, `max-25`, `max-26`, `max-27`, `max-28`, `max-29`, `max-30`, `max-31`, `max-32`. |
| `who` | text | The name the owner approves under. Must be in `owners` or `approval_accounts`; never an agent's account. |
| `at` | text | A UTC time like `2026-11-26T10:00:00Z`. |
| `via` | text | How it was made: `page` (the approval function), `local` (`approve-local`, sandboxed) or `practice` (`approve-local` in a practice project). |
| `sig` | text | Optional. Base64 of the signature over `item`, `version`, `value`, `who` and `at` (not `via`), made with the owner's private key. |
| `mark` | text | Optional. A keyed mark (HMAC) over `item`, `version`, `value`, `who`, `at` and `via`, made by the owner's command with the key set-up made outside the project; a record without a valid mark is refused unless it is signed or only stops (a pause of a team, card, role or side with a plain numbered version, the halt, a hold). Without the mark a record can only add a stop; it can never end, shorten or replace one. A stop dated more than a few minutes ahead of now is no stop, and a marked or signed record of the owner on the same item ends an unmarked stop dated only a few minutes past it. |

**How it is kept.** The store is a folder of files named by the hash of their content, `<sha256 of the canonical
JSON>.json`, so a record can be added and never changed. A record is at most 4096 bytes. **How it is signed.** The
signature covers `item`, `version`, `value`, `who` and `at` as one canonical JSON line (keys sorted, no spaces) and is
checked with the system's `openssl` against the public key named by `approval_public_key`. The checks machine holds only the
public half: it can check an approval and cannot make one. With a key set, an unsigned record is refused.

**Who is believed.** The reader (`approvals.read`) never takes three things from a record itself: who may approve
(`owners` and `approval_accounts` from `main`), what is waiting and at which version, and which values an item takes.
Those come from `main` and from the checks machine's own facts, and the record's `who`, `item`, `version` and `value` are
checked against them.
Two different values for the same item and version that are both still waiting are both refused, so a person decides.
An applied decision is history: a later, different value for the same version is a new decision.

```json
{
  "at": "2026-11-26T10:00:00Z",
  "item": "card/12",
  "value": "approve",
  "version": "98d8ab012fa0bb8931f4bc51855c6a2ac948882c",
  "via": "local",
  "who": "owner"
}
```

**Decisions on a parked card.** A choice (`drop`, `simpler`, `more`, `retry`, `restore`) is a record like any other.
Each machine pass copies in new records, reads them with the one reader and, for a valid choice, writes one comment on
the card from the checks machine's account: the sentence and `<!-- factory-choice <value> <hash> -->`, where the hash names
the park the choice was given for. The runner reads that comment, only from the checks machine's account, and releases the
card. A record for a park the card has left is refused with its reason; the page lists it.

---

## The page: `page.json` and the page issue

The page is computed, never typed: one script reads GitHub and `main` and writes two things, the page issue's body
(at most a screenful, what waits for the owner first) and `page.json`. `factory page --out DIR` writes `page.json` and
`index.html` to a folder; the checks machine pass does the same into `page_dir`. The page names the main version it was
computed from.

**Who writes it.** The runner and the checks machine. **Who is believed.** Nobody else: an agent can edit its own card but
not the page issue the settings name.

Top-level keys of `page.json`:

| Key | Kind | Meaning |
|---|---|---|
| `main` | text | The commit of `main` the page was computed from. |
| `mode` | text | `practice`, `real` or empty. |
| `approvals` | text | How strong the owner's approvals are here: practice only, sandboxed or signed. |
| `standing` | list | The owner's standing answers that have no row (the deploy answer, the yes on a plan of a fresh start): `item`, `who`, `at`. |
| `agents` | text | One sentence for the owner, said by the runner on GitHub (in its heartbeat) and only repeated by the page: how many agents can run at once, of how many are allowed, the one reason that holds the number lowest, and when it was worked out. Empty when the runner has not said it. |
| `reviewer` | text | One sentence for the owner on who looks at a risky card: two reviewer accounts, one account and two model families, or that risky cards are refused. |
| `landed` | list | The task ids landed on `main`. |
| `cards` | list | One row for every open card (below). |
| `waiting` | list | What waits for the owner: one item each (below). |
| `first` | list | The first items of the page, in the ruled order. |
| `notes` | list | Lines for the owner: a refused press, a missing account, and the like. |
| `code` | string | The reader's three sentences about the code of main (areas, the largest, those with no tests found, how much was not read); empty when the map is off. |
| `matters` | list | What adoption found that matters. |
| `owner_notes` | list | Asks of the owner that are not items. |
| `asks` | list | Numbers of the issues carrying `ask_label`. |
| `release` | object or null | The last release: `main` and `state`. Null without `staging_cmd`. |
| `waves` | list | A summary of each wave. |
| `main_failing_since` | text | When `main` first went red, or empty. |
| `last_runner` | text | When the runner last ran (its heartbeat). |
| `last_machine` | text | When the checks machine last ran. |

A row of `cards` has `n` (the card number), `title`, `stage`, `kind`, `holder` (who or what it waits for), `owner` (true
when the owner must act), `blocker` (why it is stuck, in words), `attempts`, `wait`, `checks`, `verdict`, `unproven`,
`unstable`, `recut`, `refused`, `plan_id`, `plan_items`, `updated` and `beside` (a sentence naming the pull
requests people have open on its files, a note and never a hold). A card waiting on a decision also carries
`item`, `version` and `values`. An item of `waiting` has `item`, `title`, `version`, `values` (the buttons) and
`sentence`, and may have `since`, `members` (a batch) and `screen`.

```json
{
  "approvals": "practice only: not protected from the agents",
  "cards": [
    {
      "attempts": "attempts spec 0/3, build 0/3",
      "checks": "checks none (none)",
      "holder": "a person",
      "n": 11,
      "owner": true,
      "stage": "spec",
      "title": "Card",
      "verdict": "not checked"
    }
  ],
  "landed": [],
  "main": "b11dfb3cf7efe28278be4270ec51986af0e666d8",
  "mode": "",
  "waiting": []
}
```

(The example shows a few keys of a real run's file; the file has all of them.)

---

## A server recipe

One file per server on main, `.factory/packs/<pack>/servers/<name>.json`, read only from main (`scripts/sfk/servers.py`).
The name is the file's name: lower case letters, digits and dashes. A gate names the servers its tests need
(`gate_servers`); the kit starts them from a clean checkout of main, waits until each is ready, runs the grade and stops
them, in every case, also when the run is stopped. The pack's check and set-up refuse a recipe with a problem.

| Key | Meaning |
|---|---|
| `start` | The command that starts it, in the foreground or by handing over to a daemon. Required. |
| `ready` | A command that ends with exit 0 once the server is up. Required. |
| `stop` | A command that stops it; its process group is ended after it either way. |
| `limit_seconds` | How long it may take to become ready (two minutes when absent). |
| `needs` | Names of servers that start first and stop last. |
| `env` | Extra environment variables: names with text values, never a secret. |
| `for` | A plain sentence: what needs it. |

## The as-is record of an adopted project

`factory adopt` writes `.factory/as-is.json` from the repository and GitHub alone, nothing taken from a document's own
claims, and proposes it in the settings pull request the builder account opens. **Who writes it.** `factory adopt`; **who is believed.**
Only the copy on `main` once the owner merged it. Its keys:

| Key | Meaning |
|---|---|
| `landed` | The task ids landed through the factory (`Task:` lines on `main`). |
| `before_adoption` | The commits older than the factory: the first few (`commits`, each with a `sha`), `count` of all, and `truncated`. |
| `open_pull_requests` | Each open pull request with who opened it and whether the factory did (`ours`). The factory acts only on its own. |
| `first_wave` | The numbers of the factory's own open pull requests, smallest and safest first. |
| `documents` | The twenty planning documents furthest behind the product: `path`, `bytes` and `behind_hours`. |
| `documents_counted` | How many documents there are (`total`), how many are the project's own words (`own`), and how many were left out as `generated` (snapshot and build folders) or `copies` (byte-for-byte). |
| `requirements` | Requirements the project already has: `id`, the document, and whether it counts as `served`. |
| `disagreements` | Documents out of step, one row per area and kind with its `count`, largest first (at most forty rows): a file a document names that the code lacks, or two documents that give a task two states. |
| `disagreements_counted` | How many rows there would be (`groups`) and how many single findings (`findings`). |
| `gate` | The project's gate run twice on `main`: `runs` (each `ok`), `unstable`, `note`. |
| `checks` | Each check and how it is judged: `check`, `class` (`none`, `pinned-open`, `asserts nothing`, `scripted` or `runs something`, which says only that the command starts something the kit could not class, since no list of this kind is complete: older files say `real` and are read the same), `command`. |
| `must_keep` | The tests that pass today, the set that must keep passing: `tests`, `note`. |
| `open_sites` | Places the project left open: `unimplemented` (a function that raises not-implemented), `skipped_tests` and `todo`, each as `path:line` (a short list), and a `note` saying that the kit leaves the project's own skipped tests as they are. |
| `label` | The label the factory will use (`use`) and `why`, when open issues already carry the usual one. |

The timings of the gate runs are not stored (they change on every run); only whether each passed.

---

## The hand-over of a conversation

`factory handover write NAME` keeps what a new chat needs to go on where a long one stopped, in two files and with no message
of the old chat in either. **Who writes them.** The factory's program, never a model, from what GitHub and the repository
hold. **Who is believed.** Only the file on `main`, and only while nothing but the hand-over folder has changed on `main` since its `main commit:` line:
a file written when something else changed on `main` is said to be stale and `factory handover start NAME` refuses it (publishing a hand-over is itself a change inside the folder, so a published file stays current).

| File | Where | What it holds |
|---|---|---|
| `docs/conversations/<project>.<name>.<n>.md` | `main`, by a plan pull request, so the leak scan meets it | The header, the plan changes that landed, the open questions of the plan documents, the plan documents with their commit, the owner's last approvals (the item and the value, no free text), the inbox items still open (a plain line each, with no word of what was said), what the page waits for and the name and place of the chat tool's own transcript. |
| `.factory/work/handover/<name>.local.md` | This computer only: ignored by git, and a push that carries it is refused | The same text and the last messages of the chat as the tool's adapter saved them, one `role: text` line each. |

The file on `main`, as the program writes it:

```
# Hand-over launch.1

side: planning
tool: claude-code
main commit: 0123456789abcdef0123456789abcdef01234567

Written by the factory's program from what GitHub and the repository hold. It carries no message of any chat: start the next chat from this file, never from an old chat.

## Plan changes that landed
- none

## Open questions
- none

## Plan documents
- none

## The owner's last approvals
- none

## Open in the owner's inbox (said to the team, not yet answered)
- nothing

## Waiting for the owner on the page
- nothing

## The local transcript
- none named
(its content is kept on this computer, never here)
```

A new chat starts from the file on `main` always and from the local file when this computer has it.

---

## The hand-over file of one fixed name

`factory comeback` writes `.factory/work/handover/<folder>.next.md`, once for a project and rewritten each time (no counter, and
it is not the file `factory handover write NAME` makes). It is plain lines: `mode:`, `call:`, `chat:` (the tool the chat stated, never
measured), `next:` and `unsaved plan files:`, then how to start a new day and how to go back. It is on this computer only. The note is a reminder, not a record: anything able to write files as you can write it. The mode and the approvals are read from the settings and the status page, never from it, and `factory comeback --show` says so above the note's text.

## The old task list read as evidence

`factory oldplan evidence FILE` reads JSON the chat writes: `tasks`, each `{"task", "verdict", "file", "quote"}` with a verdict of
`exists`, `partly` or `nothing`, and `left_out`, each `{"item", "reason"}`. For `exists` and `partly` the file is inside the project
and the quoted line is in it: that is all the kit checks, and the verdict is the chat's judgement. A status cell is never read.
What passes is kept at `docs/history/old-plan/evidence.json` beside the read-only copy of the old plan.

## The heartbeat and the other marks on the page issue

Some small states live in one comment each on the page issue, edited in place, so they are on GitHub and not in a file
on one computer. The format is the same for each: the comment starts with `<!-- factory-<name> <json> -->`, then a
line of words.

| Mark | Written by | State | Meaning |
|---|---|---|---|
| `factory-heartbeat-runner` | the runner | `{"at": "<time>"}` | The last time a runner pass ran. |
| `factory-heartbeat-machine` | the checks machine | `{"at": "<time>"}` | The last time a machine pass ran. |
| `factory-summary` | the account that sends it | what the last daily summary held | What was sent last, so the next is sent only when something changed. |
| `factory-cutover` | either factory account | the checklist | Which cut-over steps are done. |
| `factory-findings` | the runner or the checks machine, while it computes the page | `found`, `scanned`, `handled` | The privacy-scan findings kept until the owner records them as handled. |

A mark is read only from the login that writes it, so a comment anyone else posts is never believed. Each pass leaves
its heartbeat at most once a minute; a pass that found nothing to do writes nothing else, so the time of the last
change cannot tell a quiet runner from a dead one. A last run older than two intervals (`runner_interval_seconds`, and
`machine_wake_minutes` for the checks machine) becomes the first item on the page.

```
<!-- factory-heartbeat-runner {"at": "2026-11-26T00:00:00Z"} -->
Last pass of the runner.
```

`<!-- factory-page -->` is written at the top of the page issue's body. Nothing reads it back: the page issue is the one `page_issue` names on `main`.
