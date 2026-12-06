# Build 0.9.3, Track B: done means delivered

This is a plan, as of 2 December 2026, for track B of the 0.9.3 build; status: design only, nothing built, revised after
the other-family review of the first design, a second outside audit (the combined ruling) and the re-review (its seven
notes N1 to N7 and the finding about negative hours are applied below). Day 1
delivers this file and the failing tests in `tests/test_b092_delivered.py` (each marked `@unittest.expectedFailure` with
its known-issue id; a control with no mark passes today and must keep passing). The base is the integration branch
after merging main at the 0.9.1 release. Nothing is built before the owner has answered the question about the core's
ceiling and the revised design has been reviewed again.

An outside audit found places where the kit says "done" or "ready" for something that has not been delivered. Each was
reproduced against the real code (the failing tests are the reproductions). This track owns closing them, and "closed"
means: the owner can see the state is true on GitHub and on main, not that a function returned.

| Task | Known issue | What is wrong | Where |
| --- | --- | --- | --- |
| T14 | (test support) | `FakeGitHub` gives an issue and a pull request the same number and closes both together; it masks T8 | `tests/fake.py` |
| T6, T7 | KI-73 | a pull request merged by hand into a branch other than the project's main marks its card done | `sfk/flow.py` and its readers |
| T8 | KI-76 | `plan open` closes its card when the pull request was made but the reply and the lookup were lost | `sfk/plan.py` |
| T9 | KI-74 | a hand-over published on main, as the docs say, can never be started | `management/handover.py` |
| T10 | KI-77 | a wave's cost line sums the whole project's runs | `reporting/report_wave.py` |
| T10/T12 | KI-79 | a card's hours can be negative (found by the review of the T12 fixture) | `reporting/report_wave.py` |
| T12 (display) | KI-75 | a closed wave reads as met; the goal is not said to be unchecked | `reporting/report_wave.py`, the page |

Rules for every task here: no private names; no ticket ids outside `docs/program/`; every change has a test with a
removal proof that was run; no ceiling line is edited.

**Order.** T14 first: with the current fake the reply-lost case of T8 is masked (the fake closes the pull request with
its card because both are number 1; two of the T8 tests below fail today for that reason as well as for their own). Then
T6/T7, then T8, T9, T10 and T12 (T10 and T12 share `report_wave`). One upload per task through `tests/push.py`, each with
its change note, its removal proof named, and the core and package line counts before and after.

**The core budget.** Measured by `factory ceilings` on released main: the core holds 25,288 lines against a ceiling of
25,300, so 12 lines, shared by all three tracks. (The 27,000 and 24,960 in earlier notes are an old record, not the
ceiling.) The owner is asked to raise the core's ceiling; nothing here counts on it. New logic goes in a package module
outside the core; the core gets one call per site, and code that can move out of the core does, which frees lines.
Estimates, from reading the code (each is measured with `factory ceilings` when built, and a task that needs more says so
before it lands):

| Task | Core, net | Package | How the core stays small |
| --- | --- | --- | --- |
| T14 | 0 | tests only | `tests/fake.py` |
| T6, T7 | about 4 | about 55 | `pick_pr` moves to the package and is imported back under its name (frees about 14 and keeps `base`, about +2 inside it); `decide`, `plan_step` and the re-cut path each call the package's pure `delivered(pr, cfg)` (about +16 in all, one call and its two-way branch at each of the three `done` returns and the spec PR); `facts()` stores nothing |
| T8 | about 6 | about 40 | the whole handler (the lookup, the attach and the three cases) moves to a package module; `open_change` keeps about 6 call lines |
| T9 | 0 | about 25 | all in `management/handover.py` |
| T10, T12 | 0 | about 25 more in `reporting`, after moving `measure` and `number_at` (about 25 lines) out | all in `reporting/report_wave.py` and the page words |

`reporting` is at 2,400 of 2,400 lines. The ruling is the first way: **line-neutral**. `measure` and `number_at` (about 25
lines, a reader of a command's number, not a report) move to a package with room (named at build by the maintainer),
and what T10 and T12 add to `report_wave` (about 25 lines: the cost figures, the card-to-wave map, the new display
lines) takes the room they leave. If at build the additions are more than the lines moved, the task says so before it
lands and asks; it does not edit a ceiling line. The doctor line for done cards of a wrong target (see T6, item 8)
does **not** fit in `reporting`: it moves to 0.9.4 as KI-80.

---

## T14: one sequence for issues and pull requests in the fake

### What happens

`tests/fake.py` numbers issues from `max(issues_)+1` (`create_issue`) and pull requests from `len(created_prs)`
(`create_pr`), and `open_pr(n)` fixes pull request numbers as `100+n`, `200+n` or `300+n`. So issue 1 and the first
created pull request are both `1`, and `close_issue` closes the pull request that shares the number. On GitHub the two
share one counter, a pull request is also an issue under its own number (`issue(n)` answers for it), and closing it by
that number closes it (`PATCH issues/n`, which `onboarding/publish.py:85` relies on). Tests pass today because of the
clash, a few depend on it, and the lost-reply case of T8 is masked by it.

### Design

1. One `itertools.count` in `FakeGitHub.__init__`; `create_issue` and `create_pr` take their number from it.
   `add_issue(n)` with an explicit `n` is kept and advances the counter past `n`; `open_pr(n)`'s explicit
   `100+n` numbers stay and advance it too.
2. `issue(pr_number)` answers with the pull request's own record (title, body, state, labels from the pull request). A
   pull request is an issue under its number.
3. `close_issue(n)` closes what has number `n`: the issue, or the pull request. **It stays the one call; there is no
   `close_pr`** (an earlier version of this design added one; GitHub has none for this and the kit's own code closes a
   pull request through `close_issue`).
4. The upload of T14 removes the `expectedFailure` marks of the two T8 tests tagged T14 (a pull request of someone else
   on the branch is not taken on; one whose branch holds other files is not taken on) and of the T14 tests of this
   file, in the same commit.
5. A test that asserted a number of the old scheme (`(n, number) == (1, 1)` in `test_plan_card.PlanOpen`) is updated; the
   fast set is run after the change and every failure that is a number is fixed at its test; the change note lists them.

### Sibling search

Query: `grep -rln "class .*GitHub\|class FakeGH" tests`: one fake, `tests/fake.py`; the other tests build dicts by hand
(`gh_shapes`) and number nothing. Query for a number that relies on the clash: `grep -rn "(1, 1)" tests`: the build runs
the whole fast set and fixes what fails, listing them.

### Acceptance tests (class `TheFakeGitHubNumbersIssuesAndPullRequestsOnce`)

Negative (fail today): a new issue and a new pull request never take the same number; closing an unrelated issue never
touches a pull request; `issue(<a pull request's number>)` is that pull request's own record.
Control (passes today): `close_issue(<a pull request's number>)` closes that pull request.
Removal proof: the old numbering restored fails the negative tests.

---

## T6 and T7: a card is done only when its change is on the configured branch (KI-73)

### What happens

`flow.pick_pr` (`sfk/flow.py:547`) keeps `merged`, `merged_by` and `head` of a pull request and drops `base.ref`.
`decide` returns `done` on `merged` alone (`flow.py:1257`), and so does the plan path (`plan_step`, `flow.py:1568`) and
the re-cut path (`flow.py:1554`). In both merge modes a person who merges task/<n> into `release` (or any branch) closes
the card, while the project's main never gets the change. The merge job itself refuses a wrong base
(`mergejob.py:2783`), so this is only the by-hand merge, and a by-hand merge is the one nobody else checks.
`adopt.counted_merges` (`adoption/adopt.py:439`) does read `base.ref` and silently skips the pull request: the card says
done, the landed count and `merged_without_approval` say nothing exists.

### Design

1. **The answer is GitHub's own, and needs nothing from the runner.** `delivered(pr, cfg)` returns `yes`, `no` (with
   words) or `unknown`, from the pull request's `merged` fact and its `base.ref` against `cfg['main']` (the project's own
   name for its main branch, the `main` setting; a project whose branch is `trunk` is judged against `trunk`). There is
   **no local ancestry check** and no `reached` argument: the runner's checkout is often shallow, so an
   `--is-ancestor` question would leave every card `unknown` for ever after the upgrade, and the audit's finding is about
   the base. One variant was considered and rejected: "the commit is reachable from main, so done whatever the base".
   On real git a recovered merge of a preview branch into main makes the commit reachable while `tasks.landed` and
   `adopt.landed` stay empty, so the card would say done while the queue still holds what depends on it.
   `unknown` happens only when GitHub cannot answer: a pull request with a merged fact and **no base reads as unknown**,
   the card waits (fail closed), and it is never done. A test holds it (`test_a_merged_pull_request_that_says_no_base_waits_and_is_never_done`).
2. `pick_pr` keeps `base` (the `base.ref`, `''` when absent). No new call to GitHub.
3. **One pure function, called where the answer is read.** `delivered(pr, cfg)` is in a package module (not in the
   core) and is pure: it reads only `pr['base']`, `pr['merged']` and `cfg['main']`, so nothing is stored in `facts()`.
   Every reader calls it on the pull request it holds: `decide`, `plan_step`, the re-cut path and the spec pull
   request (so the runner at `runner.py:604`, `:608` and `:890`, the page at `page.py:182`, the health reading at
   `health.py:41`, the roster at `roster.py:101` and the plan card at `plan.py:602` all give the same answer, whatever
   arguments `facts` was given: the same pull request gives the same verdict). A test builds a plan card's `f` from
   `pick_pr` alone and calls `plan_step` with no `facts`. The owner's page can never say done while the runner holds
   the card.
4. `decide`, `plan_step` and the re-cut path read the verdict instead of `merged`: `yes` is `done`; `no` is an owned
   hold (`D('human', note=why, say=True, hold=True)`: only this card waits, in words); `unknown` is a wait that says
   GitHub could not say, never `done`.
5. **The words use the configured name, never the literal "main".** The note is "PR #n was merged into X, not <target>
   (the branch changes land on). To finish the card, open a pull request of this change into <target>", with
   parentheses and no backticks (a note never quotes a command or tells the owner to edit a file: `tests/unfit.py`).
   The wait is an owned hold, so it carries its own remedy text. The report row says "merged into X, not <target>".
6. **Readers that judge a landing by the merge.** `adopt.counted_merges` and the merge job's refusal at
   `mergejob.py:2783` already compare the base with `cfg['main']`; they stay, and are classed in the guard below as
   base-checked. `chatstart/practice.py:157` (`card_landed`) and `:220` (`check_failed`) each add `base == cfg['main']`,
   in the package, with a test (a landing by a person into another branch is not a landing).
   `reporting/health.py:201` (`github_readings`) counts merges by branch and judges no card: **no change**, said here so
   it is a decision.
7. **T7: a wrong-target merge releases nothing.** What the queue reads as landed is `adopt.landed` and `tasks.landed`;
   a merge into another branch is in neither today (`adopt.landed` reads the base), so what depends on the card stays
   unopened. A pair of tests holds it so (a wrong-target merge leaves the dependent unopened; a correct-target merge
   opens it), and the pair keeps it so while the card's own reading changes. The page and the card's comment carry the
   same note as item 5.
8. **Migration.** No card already `done` is re-judged: `flow.py:1249` returns `done` for a stage the card already has,
   and that stays, so an upgrade does not reopen history. The read-only line that would list the done cards whose merged
   pull request has a base other than the target goes in the health reading (`reporting/health.py`); it needs about 10
   lines and `reporting` has none to spare, so it **moves to 0.9.4 as KI-80** unless the maintainer
   makes room. It changes nothing either way.

### The guard is one function that every path calls

The audit's lesson from track A: a check only the runner made was bypassed by the merge job. A whole-tree test
(`tests/test_b092_delivered.py`, `EveryJudgmentOfALandingIsClassed`, in the style of `test_what_the_core_calls`) holds
it:
- it finds every function under `scripts/` that reads a pull request's `merged`, `merged_at` or `merged_by`;
- an allowlist keyed by file and function classes each one: **delivered** (its body calls `delivered`),
  **base-checked** (its body compares the base with the configured branch) or **text-only** (it reads or words what
  another function judged; the reason is written beside it);
- a new function that reads a merged key and is in no class fails until someone classes it, so a fourth path cannot be
  added without a decision. Three functions that judge a landing without reading a merged key (`counted_merges`, the
  merge job's `process`, and `report_wave.build`) are in the same list;
- today the first two tests pass (the controls); the third, that each class holds what it says, fails.
- the third test's matches (a body that mentions `delivered`, a body that compares with `['main']`) are **classing
  aids, not proofs**: they catch a function that was never touched, not a function that mentions the word and does
  not use the answer. Each function's real behaviour is held by its own behaviour tests (above), not by this one.

### Sibling search

Query: `grep -rn "\['merged'\]\|\.get('merged')\|merged_at\|merged_by" scripts --include=*.py`, and the same by an AST
walk for functions that read `merged`, `merged_at` or `merged_by` (the 16 below are what it finds). Judged:

| Hit | Reads | Verdict |
| --- | --- | --- |
| `sfk/flow.py` `decide`, `plan_step`, `recut_answer`, `reopen` | merged alone gives done / the re-cut landed | **delivered** (fix) |
| `sfk/flow.py` `facts` | the spec pull request merged, when no `on_main` is given; who merged, by number | **delivered** (fix) |
| `sfk/flow.py` `pick_pr` | the reader of a pull request | text-only; keeps `base`; moves to the package |
| `sfk/flow.py` `_ours`, `spec_step` | who merged by number; spec merged but task.json not on main (already waits on main) | text-only |
| `adoption/adopt.py` `counted_merges` | filters on `base.ref` | base-checked (already) |
| `adoption/adopt.py` `merged_without_approval`, `observed_findings` | who merged what `counted_merges` kept; words | text-only |
| `sfk/mergejob.py` `process` (`:2783`) | refuses a wrong base | base-checked (already) |
| `sfk/mergejob.py` `merged_at_head` | the job's own lost-reply check | text-only |
| `chatstart/practice.py` `card_landed`, `check_failed` | landing by a person; a merge that went late | **base-checked (fix)**: they do not compare the base today |
| `reporting/health.py` `github_readings` | merges by branch | text-only: **no change** |
| `reporting/report_wave.py` `build` | the row's state | **delivered**: says "merged into X, not <target>" |
| `sfk/github.py` `merged_prs` | closed and merged | text-only: a reader of GitHub |
| `codemap/assemble.py` `write` | its own row | text-only: not a pull request |

### Acceptance tests (classes `MergedIntoAnotherBranch`, `AWrongTargetMergeReleasesNothing`, `EveryJudgmentOfALandingIsClassed`)

Negative (fail today): merged into `release`, not done in the person-merge mode and in the job mode, with the note
"merged into release, not main"; the same answer whatever arguments `facts` is given; a project whose branch is `trunk`
is judged against `trunk` (a merge into `main` of it is not done, the note says "not trunk" and never "not main"); the
wait carries its remedy and no backtick; `pick_pr` keeps `base`; a plan pull request merged into `release` does not land
the plan; each class of the guard holds what it says.
Controls (pass today): merged into main by a person is done; merged into the project's own `trunk` is done; the queue
pair; every reader is classed; every classed function exists.
Removal proof: `delivered` replaced by "merged alone" fails the negative tests.

### Risks

- 99 uses of `merge()` in 40 test files: the fake's `merge()` learns `base` (main) so none changes meaning.
- A merge by `merge_commit` squash or rebase is judged by its base only, so the three merge methods read the same.
- A project whose branch is not called `main`: every note, the report and the doctor line use the configured name; the
  `trunk` test is the guard.

---

## T8: an unknown publication keeps the card and the rerun takes it on (KI-76)

### What happens

`plan.open_change` (`sfk/plan.py:1063-1073`) creates the card, pushes the branch, then calls `create_pr`. If the reply is
lost after GitHub made the pull request, the handler asks `gh.prs_for_branch(br)`; if that also fails (`pr = None`), it
takes the "no pull request" path: it restores the files, **closes the card**, and raises "could not be opened". The pull
request is open. A rerun is refused by the open-PR guard (`plan.py:988`) and the owner holds a closed card and an open
pull request that belongs to no card. (With the current fake this is masked: the fake closes the pull request with the
card. T14 first.)

### Design

All of it moves to a package, `planchange` (scripts/planchange/openchange.py, 140 lines against a ceiling of 150); in the
core `open_change` keeps a few call lines and is about 40 lines shorter than before (built so).

1. The handler tells three answers apart: the pull request is found (as today), **not there** (the lookup worked and no
   open pull request is on the branch), and **unknown** (the lookup raised).
2. **The owner's files are restored on every path that fails, before the answer is judged** (the restore moves above
   the split), so they are as the owner left them whether the end is "not there" or "unknown". A test checks the working
   tree.
3. **No answer from the look closes no card** (a list of pull requests can be behind the one just made, so "none" after a
   failed create is the same as unknown; ruled after the review). The card is kept and the message says what is true: "the pull request may or may not have been opened; card #n is kept; run `factory plan open`
   again and it will take it on if it is there".
4. **The rerun uses the kept card.** A rerun first looks for a kept card: the newest open card of this kind with no
   `factory-opened` record **that the kit's own accounts opened**, filtered as `queue.opened` filters
   (`queue.py:205-215`: the runner's account, the merge job's, the one the runner is logged in as; never an agent's, and
   never a stranger's: anyone can label an issue). A test: a plan-labelled card opened by a stranger is never reused. If the lookup finds **no** pull request for it, the rerun pushes the branch again and
   calls `create_pr` with `Part of #n` against the **kept card n**; it never calls `create_issue`. If the lookup finds
   an open pull request, the rerun re-attaches it. If the lookup is unknown again it raises the same kept-card words;
   the card is never closed on an unknown.
5. **What may be re-attached** (the open-PR guard at `plan.py:988` is unchanged for a pull request that has a recorded
   card): only a pull request whose author is the kit's builder account **and** whose branch tree equals the files in
   the owner's working tree. A pull request of anyone else, or whose branch holds other files than the owner's, is
   never taken on: the guard's "waits" refusal stands, and no `factory-opened` record is written.
6. **A restart between the create and its record.** The record is a comment (`<!-- factory-opened n -->`) posted after
   `create_pr`. A process that stops between the two leaves a card, a branch and an open pull request with no record:
   exactly the state of item 4's re-attach, so the rerun finds the pull request (`Part of #n`, builder account, same
   files), posts the one record, and returns `(n, number)`. A test stops the run after `create_pr` and before the
   record and checks one card, one open pull request, one record after the rerun.

### Sibling search

Query: `grep -rn "create_pr(" scripts --include=*.py`. Judged:

| Hit | Verdict |
| --- | --- |
| `sfk/plan.py:1063` (`open_change`) | **fix** (the finding) |
| `protection/steps.py:80` (`pr = pr or gh.create_pr(...)`) | no change: it looks the pull request up first, so a rerun after a lost reply finds it |
| `onboarding/publish.py:118` (the settings pull request) | not in this track; recorded: a rerun after a lost reply calls `create_pr` again and GitHub refuses a second pull request for the same head, which says something true but loses the number. For a later fix with a test |

Query: `grep -n "close_issue(" scripts/sfk/plan.py`: one hit (`:1068`), the one fixed.

### Acceptance tests (class `OpeningAChangeWhoseReplyWasLost`)

Negative (fail today): the card stays open when it is not known whether the pull request was made; the rerun takes on
the open pull request and makes no second card or pull request; a rerun that finds no pull request uses the kept card
(one card, `Part of #1`); a restart between the pull request and its record is taken on by the rerun (one card, one
pull request, one record); a pull request of someone else on the branch, and one whose branch holds other files, are
not taken on (these two fail today only because the fake closes the pull request: they pass once T14 has landed and
must keep passing).
Controls (pass today): the reply lost with a working lookup finds the pull request at once; the owner's files are as they
left them.
Removal proof: the unknown branch deleted fails the negative tests.

---

## T9: a published hand-over can be started (KI-74)

### What happens

`handover.render` stamps `main commit: <40 hex>` (`management/handover.py:157`) and `start` refuses when main is anywhere
else (`:242-247`, `then != main`). The documented way to share a hand-over is to publish it on main by a plan pull
request (`docs/COMMANDS.md`). Publishing is itself a commit on main, so the stamp is always one behind from the moment
the file exists on main, and `start` says "main is now at X" for every published hand-over. Only the local one, which
nobody published, can be started.

### Design

1. The stamp stays the exact commit (what the hand-over was written from, and the audit trail).
2. `start` stops comparing the stamp to main's tip. It asks one git question: **what changed between the stamp and
   main's tip?** `git diff --no-renames --name-status -z <stamp> <main>`: `--no-renames` so a rename shows as a delete
   and an add (a plan document moved into the folder is a removal of the plan file, and refuses); `-z` so a path with
   unusual characters is read whole. A path counts as in the hand-over folder only when it starts with
   `docs/conversations/` **with the trailing slash** (so `docs/conversations-old/x` does not). If every changed path
   (the old path and the new, of every status) is in the folder, the hand-over is current. Anything else refuses, as
   today, with the same words plus the first three paths that changed.
3. A stamp that is not an ancestor of main (history was rewritten), or git that cannot answer, refuses as today: it
   never accepts on an unreadable answer.
4. The alternative considered and rejected: a digest of the governing facts. It is stricter in one case (a plan
   document edited and reverted) and cheaper nowhere; it adds a second stamp line to the format and to
   `docs/FORMATS.md`. The path rule is one query, the one a reviewer would make by eye.
5. `docs/FORMATS.md:478` ("a file written when main was somewhere else is said to be stale") is reworded to what is
   now true: stale means something other than the hand-over folder changed on main since.

### Sibling search

Query: `grep -rn "HEAD\b.*re.compile\|main commit" scripts --include=*.py`: `management/handover.py:33` (the stamp
pattern) and `:157` (the stamp) are the only readers and writers; the other `HEAD` patterns are unrelated.
Query for other exact-commit comparisons of a stored stamp with main's tip: `grep -rn "rev-parse --verify -q
refs/remotes/origin" scripts --include=*.py`: none other compares a stored stamp; the build re-runs it and lists the hits.

### Acceptance tests (class `AHandOverPublishedOnMain`)

Negative (fails today): main moved only by publishing the hand-over file under `docs/conversations/`: `start` returns the
prompt.
Controls (pass today, must keep passing): a change to a plan document since the stamp refuses it; a plan change after
the publication refuses it with "main is now at"; **a plan document renamed into `docs/conversations/` refuses it** (a
name-only diff would show the new path alone and accept it: this is the guard on item 2).
To add at build time: a stamp that is not an ancestor refuses; git failing refuses; `docs/conversations-old/` is not the
folder. Removal proofs, run at build and recorded in the change note: the path rule replaced by `True` fails the controls;
**and `--no-renames` removed from the git call fails the rename test** (the proof that the flag, not luck, keeps a
renamed plan document from being accepted).

---

## T10: a wave's cost counts the wave's cards' runs (KI-77)

### What happens

`report_wave.cost(records)` (`reporting/report_wave.py:100`) adds up every `run` entry of the project's ledger, whatever
card or wave it belonged to. The report says "wave 3 cost X" with the cost of the project so far.

### Design

1. A run entry carries `agent`, which the runner always writes as `<role>#<card>` (`runner.py:965`, the `watch` call).
   `cost(records, cards)` takes the wave's card numbers (known in `build`: the rows' `card`).
2. **Three figures, one rule for which wave a run is in.** The ledger's `agent` ends in `#<card>`. The card's own body
   says its wave: **a run whose card carries a `Wave task: <wave>/<id>` marker belongs to that marker's wave, a
   superseded card included** (a second card for the same task has the same marker; the map is by card number, not by
   task key, which is why `queue.opened`'s key map is not used as it stands: it keeps one card per key); **a run whose
   card has no marker** (plan cards, lessons cards, cards opened by hand) is `other_cards`. The map is read once: the
   one listing of the label's issues the queue already makes (`gh.issues_all`), parsed with `queue.MARK`, and only a
   card the queue's own accounts wrote counts (the filter of `queue.opened`: a stranger can paste a marker). A run of a
   card not in the listing is `other_cards`. `cost['project']` is every run (`{'runs', 'minutes'}`), so the owner still
   has the total. A run of another wave's card is in `project` and in that wave's own report only.
   Example: two waves, one run of a card of wave 1: wave 1 shows 1, wave 2 shows 0, the project shows 1.
3. **There is no `unattributed` key.** The runner always writes `<role>#<card>`, so such a key would always be empty,
   and printing it in every wave would count a run twice. (An earlier version of this design had it.)
4. The shape stays "role -> {runs, minutes}" for the wave's own part, so what reads it keeps working; `project` and
   `other_cards` are keys no role is named (roles are the fixed set in `sfk/flow.py`).
5. **Which "not measured" applies to a wave with no run.** The texts are "no run records were given" (no records), the
   broken-chain text, and "no run minutes were recorded" (the ledger holds no run at all). A wave whose cards have no
   run, given a ledger that reads fine and holds runs of other cards, is none of them: its own part is absent and
   `project` (and `other_cards`) show where the runs are. (Built so: the third text applies only to a ledger with no
   run at all.)
6. `docs/COMMANDS.md` (the report's cost line) gains a sentence: the wave's cards' runs, the project's total, and the
   runs of cards in no wave, apart.

### Sibling search

Query: `grep -rn "report_wave.cost\|cost(" scripts --include=*.py`: `reporting/report_wave.py:100` (the function), `:167`
(`card_cost`, per card from the card's own comments: already per card), `:180` (the caller in `build`);
`adoption/cutover.py:111` is a different `cost` (a message). Query for other whole-ledger sums:
`grep -rn "records.entries()\|\.entries(" scripts --include=*.py`: the build lists every hit and judges whether it sums
across cards; this design found only `report_wave.cost` doing so.

### Acceptance tests (class `TheCostOfAWave`)

Negative (fail today): a run of a card in no wave is not the wave's (a plan card's run is in `project` and `other_cards`
only, and the wave's builder row has the one run of its own card); `project` is `{2, 7.0}` and `other_cards`
`{1, 5.0}` for the example; a superseded card's run is in its marker's wave and not another's (a control and a
negative); a card written by a stranger with a marker is not in the wave; a wave with no run of its own has no role rows and the project total still says so. Each
uses a real `<role>#<card>` agent id, not `x`.
Control (passes today): a ledger of the wave's own card's run is counted; there is no `unattributed` key.
An existing test changes at build time: `test_report_wave.py` `test_agent_runs_and_minutes_by_role_come_from_the_records`
writes its runs with `agent='x'`; it is rewritten to write `<role>#<card>` ids. The change note says so.
Removal proof: summing every run again fails the negative tests.

---

## T12 (display half): the report says what the kit did not check (KI-75)

Sequenced with T10 in `report_wave`; the second half of T12 (judging a target) is not in this track.

### What happens

A wave whose tasks are all landed or dropped reads "wave wave-1 is closed", and a reader takes that as "the wave's goal
was met". The kit has not checked the goal. A measure that the wave named is shown as "before 3.0, after 3.0 (target
2)" with no word that the kit does not judge the target.

### Design

1. The disposition and the goal go on separate lines: `tasks: closed (1 landed, 1 dropped)` and
   `goal: not checked by the kit`.
2. With no measure the report says `measure: none set`; with a measure, the measure's line ends in
   `target not judged by the kit` (the numbers stay as they are).
3. The page's line for the wave follows the same rule (`summaries` in `report_wave`, the page words), so the page
   and the printed report never disagree.
4. `docs/COMMANDS.md` says the same once.

### Sibling search

Query: `grep -rn "is closed\|'closed'" scripts/reporting scripts/sfk/page.py --include=*.py`: the printed line in
`report_wave.run` and `summaries`; the page words are read by the build, and each is changed or judged there.

### Acceptance tests (class `TheReportSaysWhatTheKitDidNotCheck`)

Negative (fail today): the two lines and `measure: none set`; the measure line with the words that the target is not
judged.
Reporting is at its ceiling; see "The core budget" for how this stays line-neutral or carries a ceiling line.
Removal proof: the old single line restored fails the tests.

---

## A finding on the way: a card's hours can be negative

While reading the fixture of T12 the reviewer saw `-25960.0 hours` on a card's cost line. The cause is in the fixture
and in the code. The fixture opened the card in 2030 and dated the landing commit 2027, and `report_wave.build` (the
`row['hours']` line) takes the landing commit's committer time less the card's creation time with no check. In the
fixture the dates are made up; **in real use the same sign comes out whenever the commit is dated before the card was
opened**: a clock that is behind, a change replayed with an old committer date, a card opened for a change that had
landed. A duration is never negative, so this is a defect, not a fixture artefact. It is written down with a failing
test (`AnOddCardClockIsNotNegativeHours`, KI-79) and the fix is small: say
`hours` is unknown when the end is before the start. It lands with T10/T12 in `report_wave`, line-neutral.

## A4 (a design, to be reviewed before it is built): a bound on replanning one goal

Wave 3, optional, for long projects. It builds on track A's T11 (the rounds, a verdict is a distinct rejected head) and on P1 of
track C (the count of those verdicts); its code waits for them, and what can be written without them (the setting, the
goal link, the pure counting function, the words, the tests) goes first.

### What happens

T11 and P1 bound what one **card** may spend: four verdicts at most, and with `review_verdicts_max` a number the owner
sets. Nothing bounds what one **goal** may spend across cards. A card is dropped or parked, the plan replaces its task with
another one that is valid on its own (it passes the plan check, the grade, the review), and the replacement spends its own
four verdicts; and again. Each candidate is within its limit and nothing says that the goal has now been tried twelve
times with no progress. The kit does not know that the replacement is "the same goal": a task's key is `wave/id`, and a
replacement is a different task.

### Design

1. **The goal link is written in the plan, not guessed.** An optional key on a wave task, **`replaces`** (not `goal`: a wave task already has a required `goal`, its text, in `queue.FIELDS`), naming the key of the
   task it replaces or continues (`"w1/a"`); with no key the task is its own goal. A replacement is often written after
   the original was taken out of the plan, so `replaces` may name a key that is **no longer in any wave file, as long as a
   card with that `Wave task:` marker exists** (read through `queue.MARK`). The plan check refuses a key with neither a
   task nor a card, a cycle (the cycle walk `plan.validate` already makes over `depends`, reused for this chain), and a
   chain longer than ten; the chain must end at a key that has a card or a task. The root is the end of the chain. **The
   link is new information**: the review found no existing link between a replacement and the task it replaces.
   **Why not the `requirements` (the R-ids)?** Several tasks serve one requirement without replacing each other, so the
   same R-id would join siblings and count the work of one as the failure of the other. The plan check therefore only
   **notes** (never refuses) a `replaces` whose task shares no requirement with the task it names, when both are in the plan.
2. **The setting.** `goal_replans_max`, an integer 0 to 50, in `DEFAULTS`, **0 = off, the default**: no limit, nothing
   reads it. An owner setting (SETTINGS.md row, the doctor says what it does). No profile turns it on.
3. **What is counted: candidates that failed, once each (cards, not verdicts).** A candidate is a card of the goal: the
   cards whose marker names a key of the chain, read through `gh.issues_all(label)` and their markers directly (not
   `queue.opened()`, which keeps one card per key and would hide the earlier candidates), the queue's own accounts only. It
   counts when it ended without landing for a reason of its own. The reasons are a **table** in the code, one test per row:

   | the card's end | counts? |
   |---|---|
   | parked out of attempts, or at the verdict limit | yes |
   | closed by hand | yes |
   | closed as done by the factory while its change is not on main | yes |
   | dropped by the owner's own decision | yes, once (a `drop` of the goal item does not count the goal's remaining tasks again) |
   | a card sent back by `req_sig` (a changed or retired requirement): nothing closes a card for a plan change, the same card is reopened, so it is the same candidate and not a failed one | no |
   | parked waiting (the runner's side, rate limit, network fault, a person's answer), unguarded, advisory, inherited, dropped_dep | no |
   | landed, or still live | no |

   One count per card, so a reopened card adds nothing; a re-cut or a simpler cut (`st['recut_used']`, `st['simpler_cut']`)
   is the same candidate. The count is built from the facts `dependency_waits` and `holds()` already read for the pass.
   The bound counts **declared replacements only**: a planner can leave `replaces` out. **The owner's approval of the
   plan change is the control** for that. The plan check adds a NOTE (never a refusal) for a task with no `replaces`
   whose title or paths equal those of a task that has a dropped or failed card; it needs the cards, so it is built
   with the hold, and the pure rules above do not need it.
   Counting cards is the ruling: easier to say to an owner ("3 replacement cards for this goal did not land").
4. **The limit and the one decision.** When the failed candidates of a goal **exceed** `goal_replans_max` plus the allowance the
   owner has given, the queue **does not open another card for any task of that goal** (the place it holds a task for a
   closed card: `holds()` and `hold_items`), and the page gets **one** item for the goal: the open obligation in words
   ("Goal w1/a has had 4 candidates fail across cards #3, #7, #9 and #12 and has not landed; 3 replans were allowed"), and the
   choices `more` (one more allowance) and `drop` (the goal's remaining tasks are dropped for good). The item follows
   `hold_items`, `item('goal', root)`, its **version `goal:<failed>:<allowance>`**, so a stale press does nothing.
   - **The allowance**: `goal_more` is added to `flow.COUNTERS` (the ledger accepts only those names and ignores what
     follows the number), so the goal's allowance is the **sum of `goal_more` over the ledgers of the goal's cards**; the
     root in the line is for the human reader only. A second `more` for the same count is refused, as P1's.
   - **What `drop` does to the goal's cards.** A drop is final for that root: **no new card opens for any task of
     it**, and a card of it that is live goes on to finish its run (it is not stopped mid-run). The item says so in its
     words, and that to try the goal again the owner writes a task **without `replaces`**, which is a new root.
   - **A task with no card yet cannot carry the `dropped` label** (that needs a card). `drop` therefore writes a **drop
     record on the goal's newest card** (`Factory count: goal_drop`, in the same ledger), and the queue reads it: every
     task whose chain ends at that root is held for good. A `drop` writes it once.
   **A resume is the owner's press of `more`**: nothing resumes by itself and no timer is added.
5. **An unrelated goal goes on.** The count and the hold are per root: another goal's cards open and run as before, and a
   goal below its limit is not touched.
6. **Reuse, no new machinery.** The hold and the item use `queue.holds` and `hold_items` and the owner's press of
   `decisions.py`; the park words use `choicewords`; the count is a pure function in `planning` (the owner raised its
   ceiling to 900 and the core to 30,000 on 2 December; `factory ceilings` is run first at build) that reads cards and their
   `Factory count` lines; no scheduling component, no new notifier. `goal_replans_max` goes in `guardkeys` with the
   direction **"raising weakens, and 0 (off) is the weakest"**, so an agent cannot switch it off, with a test as K-1 has. The count reads **only**
   the runner's own lines and the cards' labels and markers, never GitHub's reviews (a dismissal erases them), and only
   cards the queue's accounts wrote.
7. **Off means unchanged; on counts from the upgrade.** With 0 nothing changes. Turning it on counts the failed candidates
   there are at that moment (a project may find a goal already over its limit: the item says so, and `more` is how the owner
   goes on).

### Sibling search

Queries (run at build, hits listed): `grep -rn "Wave task\|queue.MARK" scripts` (every reader of the marker);
`grep -rn "hold_items\|holds(" scripts` (where a held task is said); `grep -rn "waiting:" scripts/sfk/runner.py` (what a
wait is, so the count can leave it out); `grep -rn "verdicts_more\|parked_why" scripts` (P1's write and reader, to mirror).

### Acceptance tests (to write first, each with a revert proof)

- Four candidate cards for one goal (the original and three replacements), each valid, with 3 as the setting: a fifth is not opened, and one item names the
  goal, the cards and the open obligation (fails with the limit removed). The same four with the setting at 0: all four
  open. An unrelated goal in the same wave opens its cards while the first is held.
- The boundary: max 1 with one card is not held until the second candidate fails.
- The reasons table: one test per row (the two that count and the dropped/closed ones above, and each that does not).
- An owner's drop counts once and a `drop` of the goal item does not count the remaining tasks again; a plan-change
  closure does not count; a card closed by hand counts; a card closed as done by the factory but not on main counts.
- A stale press (version `goal:<failed>:<allowance>` of an earlier count) does nothing; `more` allows one more and a second
  is refused; `drop` on a task with no card is held for good by the drop record on the newest card.
- The plan check: a `replaces` naming a removed task that has a card passes; naming neither task nor card is refused; a cycle
  and a chain of eleven are refused; a task whose `replaces` shares no requirement with the task it names is noted.
- The guardkeys direction: raising or setting `goal_replans_max` to 0 by an agent is refused (as K-1's).
- A card reopened by `req_sig` is not counted twice and not counted as failed. `drop` opens no new card for the root and
  leaves a live card of it to finish; the item's words say the drop is final and how to try again (a task without
  `replaces`). A release with `fresh` leaves `goal_more` and `goal_drop` standing. The drop is written as
  `Factory count: goal_drop +1` (the ledger's pattern needs a number).
- A task with no `replaces` and the title or the paths of a task with a dropped or failed card is noted by the plan check.
- A re-cut or a simpler cut is one candidate. Turning the setting on over a goal already past its limit says so.

### Open questions for the reviewer

Answered by the review: the link is `replaces` (new information), the unit is failed cards, the count and goal rules go in
`planning`, the hold and the page item are core. Nothing is open before P1 and T11 land.

## What only a real GitHub and a real project can show

- That `base.ref` on the pull request rows GitHub gives for the list and for a single pull request is what this design
  reads, for the three merge methods, on a real repository.
- That a lost reply after `create_pr` leaves exactly the state the fake makes with `fail(..., after=True)`, and that the
  builder account's pull request carries `Part of #n` and a branch tree equal to the owner's files.
- That the agent id of a real run is `<role>#<card>` in every path that writes a `run` entry (the tests write it by
  hand; the build reads every writer of `rec.append('run'`).

## Open questions for the reviewer

1. T6: should the doctor line for done cards whose base was not the target (item 8) be in this track or wait? The design
   includes it (read-only).
2. T9: the path rule as written, or the digest? The design says the path rule.
3. T12 and the reporting ceiling: line-neutral by moving `measure` out, or a small ceiling line? A maintainer decision.
