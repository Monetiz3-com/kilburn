# Build wave 2: five tasks

This is a plan, as of 25 November 2026, for wave 2 of Kilburn's own build; status: built in the first landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

The next five tasks of the [Master PRD](PRD.md), in order. One builder takes them one at a time on the integration
branch; a reviewer on the other model reads each task's commits; the coordinator verifies and keeps this list.
Later tasks stay as one line each until this wave is done. Reasons are in the [stress test](STRESS-TEST.md).

Rules for every task: test first, and keep the failing output; standard library only; every subprocess through
`common.run`; fail closed; the smallest diff that does it; one change note under `changes/`; the full suite, `ruff`
and `factory fragments check` clean before the commit; nothing under `.github/workflows`.

## T1. An acceptance test may not import the code it judges

- **Why:** a test that imports the builder's code can be made to pass without checking anything.
- **What:** when the merge job grades a spec pull request, refuse a new acceptance test that imports or reads a
  module under the task's own `paths` (the files the build may change). Python first: `import`, `from ... import`,
  `importlib`, `runpy`, `exec` of a file under those paths. The refusal names the line.
- **Where:** `scripts/sfk/mergejob.py` beside the fail-by-running check; settings read from main.
- **Done when:** a spec whose test imports a file under its task's paths is refused; one that drives the product
  through a command line or HTTP is accepted; a test that imports the standard library or a helper outside the
  paths is accepted.
- **Not building:** other languages (a config list of patterns is enough for now).

## T2. A failure that is not the task's fault is a wait, not an attempt

- **Why:** a usage limit, an expired sign-in or a lost network must not use up a task's three attempts.
- **What:** when an agent run ends, classify its output with a config list `wait_patterns` (usage limit reached,
  not signed in, network unreachable, rate limited). A match puts the card in a named wait with the reason and a
  retry time, counts no attempt, and shows in `status` and `health`. Three waits in a row on one card count as one
  attempt and say so. A wait never loops silently: each has a deadline in config.
- **Where:** `scripts/sfk/runner.py`, `flow.py`, `adapters.py`; defaults in `common.py`.
- **Done when:** a run that prints a usage-limit line leaves the attempts count unchanged and the card waiting
  with a reason; after the retry time it runs again; three such waits count once; an ordinary failure still counts.
- **Not building:** reading the real reset time from each model tool.

## T3. The end of the ladder: the other family, then a plain choice

- **Why:** a parked task must reach the owner as a choice they can make, not as a technical problem.
- **What:** when a side runs out of attempts, before parking, run the same job once with the other model family
  (config: which runtime is the other one). If that also fails, park the card with one comment that offers three
  choices in plain words, each with its consequence: drop it for now, accept a simpler version, allow more effort.
  `factory release-card ISSUE --choice drop|simpler|more` records the choice: `more` adds three attempts (once per
  card); `drop` closes the card as dropped and lists the cards that depended on it; `simpler` sends it back to the
  spec stage with a note. Cards that depend on a parked or dropped card wait and use no attempts.
- **Where:** `scripts/sfk/flow.py`, `runner.py`, `scripts/factory.py`.
- **Done when:** after three failed attempts the other family runs exactly once; a second "more" is refused; a
  dropped card's dependents show as waiting on it; the comment is posted once.
- **Not building:** the re-cut step (the primary side rewriting the task); that is the first task of the next wave.

## T4. One writer for the status page

- **Why:** three pieces of code compute status in three ways, and labels can be set by anyone.
- **What:** `factory page` computes every open card with the same `facts` and `decide` the loop uses (with
  `on_main`, the manifest and carried approvals), plus what landed from `Task:` lines on main. It writes one JSON
  file and one page body: items waiting for the owner first, then each card with who holds it, attempts used, any
  wait and its reason, and the evidence class of its checks. The first line names the main version it read. It
  writes only when the content changed. The issue it edits is named in config on main, not found by author.
- **Where:** a new `scripts/sfk/page.py` that replaces what `healthpost.py` computes; `health --post` calls it.
- **Done when:** a card whose label says `stage/done` but has no `Task:` line on main is not shown as done; two
  runs with no change write once; the owner's items come first even when the body is cut; the body names the main
  version.
- **Not building:** the web page with buttons, or anything in the cloud.

## T5. One pass of the checks machine, with no GitHub Actions

- **Why:** testing and landing must run as one script on a machine the builders cannot touch.
- **What:** `factory machine --once`: fetch; test main alone once per main version and, if it is red, post "not
  run: main red" on open changes instead of failing them; grade each open change on its exact version in a clean
  checkout (the existing merge job grading, which already refuses to run without its container wrapper); land what
  is approved; run `factory page`; exit. Every change it was asked about ends the pass with a result: passed,
  failed, or not run with a reason. A lock that survives a crash and a reboot.
- **Where:** `scripts/sfk/mergejob.py` and a small new entry in `scripts/factory.py`.
- **Done when:** with the in-memory GitHub, one pass grades, lands and refreshes the page; a red main fails no
  change; a second pass with nothing new writes nothing; a stale lock from a dead process does not block it.
- **Not building:** the cloud template, waking and sleeping, deploys.

## Rulings made while the wave was built

Decisions the coordinator made on questions the builder and the reviewer raised. Each is part of its task.

- **T2.** The agent's output is searched for a wait only in its last twenty lines. A card parked because a wait
  passed its deadline offers two choices only: `retry`, after the named cause is fixed (the wait is cleared and no
  attempt counter changes), and `drop`. `simpler` and `more` are refused there, with the reason.
- **T3.** `simpler` runs nothing on the old spec: the card waits, with no attempt used and no counter reset, until
  the re-cut of wave 3 narrows it. `more` adds the number of attempts set in config on main, once per card; the
  command line cannot choose the number. Leaving a park clears its "choices offered" mark.
- **T4.** Done is counted only from `Task:` lines on main, for open and closed cards alike.
- **T5.** A setting on main, `checks_on`: `runner` (default) or `machine`. With `machine` the runner posts no gate
  result; the machine runs the scan and the tests for each open change on its exact version and posts the results
  itself, and a gate result posted by a builder or reviewer account never counts. A red main is tested once more
  on a later pass: if it then passes, work goes on and the page says main is unstable; never a third run for one
  version. Every result line says what happened in true words: landed, landed with a warning, failed, waiting for
  approval, or not run with the reason. A missing page setting does not hide the results of a pass.

## After this wave, one line each

Re-cut by the primary side; secondary checks (steps 3 and 9) and review of risky builds only; the queue from the
approved wave file; hidden acceptance checks; the plan chat and its files; the dashboard function and the approval
record the machine honours; release and rollback; the change path; skills installed into both model tools; one
engine and the documents brought into line.
