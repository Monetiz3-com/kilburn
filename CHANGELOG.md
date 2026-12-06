# Changelog

This is a record of 22 November 2026 onwards: every change to Kilburn that someone using it would notice, newest first.
All notable changes are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [semantic versioning](https://semver.org/).

## [Unreleased]

## [0.9.3] - 2026-12-06

Version 0.9.3 (beta). Proven: the tests pass (9,399 in the fast set, on Python 3.13 and on Python 3.9, 10,062 in the
full set, the fast set on a Mac with Apple's own Python 3.9 from a folder with a long name, and the Windows files on
GitHub's hosted Windows runner on Python 3.9 and 3.13), independent reviewers checked the changes, and the freeze
commit is 4fca8afb0. Not proven: the kit has not yet met a real run with an owner,
a real model tool and a real GitHub. The first run, on a practice repository, comes next, and 1.0.0 follows it. What
is known to be wrong, and when it is planned to be fixed, is in [docs/KNOWN-ISSUES.md](docs/KNOWN-ISSUES.md); testers
are welcome.

### Added
- A new plan states its goal. A plan for a project with no landed work needs a short "Goal contract" in
  `docs/plan/requirement.md`: what must not happen, where it is judged, who observes the end result and what that
  observer sees that decides pass or fail. `factory plan check` and `factory plan open` ask for it in one plain
  sentence; cards that are already open keep running.
- A wave can name a check of its goal: a journey that prints one `ok` or `FAIL` line for each thing it observes, and a
  deliberately wrong control that must be seen to fail. After the wave's last task lands, the machine runs both once
  on the delivered version in a clean copy and records `verified`, `failed` or `awaiting evidence`. The wave report
  and the page show it beside the wave's closing, never in place of it, so green tasks with a wrong result leave the
  goal open.
- A wave's report now says whether its measure was `met`, `missed` or `unknown`, and why every waiting task waits: a
  dependency, files another card changes, no free builder, a hold, a cycle, a full owner list, or a card held at its
  start.
- A limit on replanning one goal: `goal_replans_max` (no limit by default). A task may say which task it `replaces`;
  once the cards of one goal have failed more times than the number allows, the queue opens no more cards for that
  goal and the page asks you once: one more try, or drop the goal for good.
- Before the first build of a normal task, the builder's side is asked once, in a read-only run, what it relies on,
  where in the code the names the task changes are used, and which files only look like users. The result is posted on
  the card and checked against the code. A blocking assumption becomes the card's own question.
- A review that finds a defect in a file another task owns opens one linked card for that cause, however many reviews
  find it. No agent reads that card until a person with write access comments `FACTORY TRUST`.
- A change request now needs to name a blocker (a requirement of the card, and a file and line, or a check that did
  not pass). A request that names none costs no round: the same reviewer is asked once more to name one or approve,
  and then you choose to accept or drop. Remarks that blocked nothing go on one follow-up card.
- The kit runs each acceptance test a second time in a fresh copy, with the project's own test settings and plug-ins
  left out, and reads a report file, never printed text. The setting `rerun` is `report` by default, so it only says
  what it would refuse; `acceptance` and `all` refuse.
- A setting, `plain_builds_checked_by_other_family` (off by default), makes the other model family check a plain build
  as well as a risky one, at the cost of one more model run for each plain build.
- A setting, `plan_acceptance`: a plan's acceptance lines that name no test, command or check are noted by default,
  and refused when new if you set `refuse`. A spec's own acceptance lines must name what decides them.
- A setting, `agent_code_guard`, lists the kinds of code the guard refuses in practice mode: a script the task wrote
  (the default, as before), and now, when you list them, a program written on the command line, a container run, a
  test or build tool told to load a file the task wrote, and a program outside the work area. Real mode, which runs
  agents in a container, has no such limit, and each refusal says so.
- `factory fresh uninstall --undo all` removes in one command every item the kit can show it made. It prints the list
  first, asks you to type `all` once, and checks each item again as it goes. What lives on GitHub or beside the
  project is printed last as commands you run yourself; the kit never runs those.
- The status page says what a usage limit is waiting for: since when, whether the time to try again is the tool's or
  the factory's own, and after how many hours a waiting card is handed to you.
- `factory plan check` names the requirements it did not reach when it runs out of time, and says to run it again; the
  next run goes on from where it stopped.
- `factory publish-check --public ADDRESS` allows a private name inside the public copy's whole address, and only
  there, so a public copy under an account whose name is private can pass the check.
- More publishing tools are on the list of commands an agent does not run (package, container and release uploads),
  each with a test; their read-only forms stay allowed.
- The guard judges more ways of running code the task wrote: `python -m` with a package or in its attached form, the
  modules that run a file (`cProfile`, `trace`, `pdb`, `runpy`) and those that run text, `uv run` with `-m` and its
  folder and requirement options, `uvx` after its value options, `deno test`, `bench` and `install`, and a package the
  task wrote run or installed through `uvx`, `uv tool`, `uv run --with` or `pipx`. A package by name from the
  registry, and a folder or command that was there at the start, are not refused. The settings page says what is still
  not judged.
- On a Windows computer, `factory precheck` runs the same checks as anywhere else and adds one line that is no
  problem: the kit starts no agent on Windows itself yet, and agents run inside WSL.
- `factory doctor` says when the GitHub command line tool is signed in as another account than the runner's, when the
  runner has no key of its own: with two accounts signed in, a switch to the builder would make the runner read the
  cards and post its marks as the builder. It names both logins and says to switch back.

### Changed
- Every page opens with what Kilburn does for its owner: from functional spec to finished software, in plain words
  before how. The install sentence, with its commit, is given in the release notes and on the Kilburn page, and the ci
  workflow runs macOS only when its "macos" box is ticked.
- A table in the requirements (a header and a rule line) is one requirement per row. A table that an older plan made
  one requirement stays as it was, with its rows marked beside it; the first edit of the table reopens its cards once,
  and a replan that names the rows retires it.
- A card follows its task. When the plan changes a task's goal, acceptance, paths, what it must not change or how it
  is undone, or what it needs from other tasks, the open card changes with it and is checked again; a change only in
  spacing does not. A card whose task is in no wave file waits for you with two choices instead of being held with no
  way out. A task moved to another wave keeps its card.
- A card is judged at most as many times as the settings allow, plus one, as the documents say; a re-cut no longer
  starts the count again. The words that tell you how many tries a card had before it was parked count the tries before
  a re-cut too.
- The roles that review a change now read the same goal and acceptance the builder does, and a later reply replaces an
  earlier one. A change to what a card asks after its approval takes the approvals back and sends the card to be
  checked again, and the merge job refuses to land on a difference.
- A requirement that changes takes back the approvals of the old version and leaves any request for changes alone,
  whether a person or a checker made it.
- A card is done only when its change was merged into the project's own main branch; a merge into another branch makes
  it wait for you with a note that says where it was merged. A card's closing is said by who closed it, as GitHub's
  events name them, and no longer called "closed by hand".
- A run whose tool reported no tokens is recorded as `unknown` instead of `0 tokens`, and the wave report says so.
- Set-up asks again when you press Enter at "is this the repository you mean", "does anything build or go live by
  itself" and "can this project's own commands reach a cloud account or a server": it asks again, says what a no does
  there (for example "Please type y or n (n stops set-up)."), and fills nothing in for you.
- In practice mode, the question whether this project's own commands can reach a cloud account or a server says that a
  practice project with nothing real in it answers no, only when set-up found no deploy file and no sign of a deploy;
  and when the answer cannot be checked and no deploy file was found, the refusal puts first the way to say so
  yourself.
- A second set-up with the same answers no longer opens a settings pull request that equals `main`; it says there is
  nothing to merge.
- The question about words and links that look like names shows the first twelve names of a long group and how many
  more, and the file that holds them all, instead of one very long line. The one typed yes still covers every name.
- `factory fresh uninstall` lists as the kit's only what it can show was the kit's: a card only when one of the kit's
  accounts opened it, a branch only when it is named as the kit's. The rest are counted and named as not shown to be
  the kit's, with no command.
- The item for whoever administers GitHub names the likely secrets by strength: files holding a key of a known shape
  first, then a secret written beside its name, then files known only by their name.
- Set-up reads a large project's files for deploy signs once, not four times; `doctor`, `status` and `adopt` say what
  they are doing when a step takes more than three seconds.
- Set-up's list of older settings it changes, and the old value beside each question, say each value as one clean
  line.
- Set-up's first disk line, the proof of the gate and `doctor` give the same figures for the disk.
- The search of names on a very large main works in pieces, so a main on which git is slow no longer fails on every
  run.
- The publishing guide says what a release after the first does.
- On a Windows computer the kit starts no agent, in any mode, and says why in one sentence (`run` and `machine` refuse
  first; what only reads, and set-up, work here); to run agents, run the kit inside WSL. The guard blocks a tool whose
  name is a shell (`PowerShell`, `pwsh`, `cmd`, `Terminal`, `Shell`, `exec`, or a server's `run_command`) other than
  `Bash`, on every system: a tool the guard did not know was allowed whatever it ran.
- The kit reads and writes its own whole text files as UTF-8, and writes them with `\n` line ends, on every computer,
  not in the computer's own code page. A few smaller files (locks, event and error logs) and the text of commands the
  kit runs do not name UTF-8 yet; that makes no difference on Linux or macOS.
- The publishing guide takes private figures out of the listed change notes at every release, not only the first.
- Every page opens with the line "From functional spec to finished software.", then what the page gets you and who it
  is for; the README, the positioning page, the product document and the package description describe the kit as the
  repository's About does. No page lost a fact.
- The two-account page says which keys may be a `gh` login you already have: the builder's may (its powers are not
  tried, and it reaches all the account can reach), the reviewer's never; and that your own login must stay the active
  `gh` account, or the runner acts as the builder.
- The first-hour guide says what a first practice run showed was easy to miss: the practice repository is in an
  organisation, because the extra account's fine-grained key cannot reach a repository under your personal account;
  three terminals are open, and you start the two loops; on a Mac the key from `claude setup-token` goes in both loop
  terminals; a key can be typed at a silent prompt so that it stays out of the shell's history.
- In job mode, where GitHub's plan for the repository offers no branch protection, the merge job says it does not
  merge, and that a person merges the change on GitHub or the plan is changed.
- The install sentence is given in the release notes and on the Kilburn page the repository's website link points to;
  the repository's description says what Kilburn does.
- The roadmap plans, for 0.9.4, notes on what the code means beside the code map, with a running count on the status
  page of how much of the code has a current note.

### Fixed
- On a Mac with Apple's Python: the version setter also clears the cache Python keeps in a folder of its own, and five
  tests that assumed Linux or a short temporary folder now pass there. The fast set makes its tests' projects under
  `/tmp` when the temporary folder is inside your home folder, where your own tool settings sit above them.
- The tool hook that cannot be started (an interpreter that is gone after an upgrade, a broken launcher) is a refusal
  again, not "no objection".
- The cut-over no longer lists the factory's own spec pull request as held until it ends.
- A merge whose outcome is not known is no longer called "refused", and the check of what reached `main` against what
  was graded is not lost when a reply is lost or the kit stops; a definite "no" from GitHub is said as one.
- A refused set-up leaves nothing in `.git`: its record of what it wrote and the pointer to the default branch are
  taken back, and a good earlier set-up's record is left as it was.
- `factory plan open` keeps its card when it is not known whether the pull request was made, puts your files back
  however the run ends, and no longer switches your branch; the next run takes the pull request on. Names with accents
  or quotes are read whole.
- A stop between the builder opening its pull request and the end of the run no longer leaves a card on an adopted
  project waiting for good.
- A card whose pull request was closed without merging, or whose work goes back to an earlier state, waits for you
  with words that say what is known.
- A heading inside a code block on a card no longer starts a section of the card; a block that is never closed is
  named.
- A name a spec or a trace cites is checked against the code map: a name only in a comment or a string is refused. A
  quoted line whose search ran out of time is no longer a pass.
- The plan check no longer takes a slash in a sentence ("GET /api/orders") for a command.
- `oldplan take` leaves ticked items out and names blank cells; `oldplan evidence` shows each quoted line with the two
  lines around it and marks a quote inside a comment block or docstring as a comment.
- `factory handover start` now accepts a hand-over published on main, which is the way the documents say to share one.
- The wave report counts only the wave's own runs, says its own total, and says the goal is not checked by the kit
  instead of "closed" alone; `factory practice` counts a landing only into the project's own main.
- Doctor no longer calls the skill copies another project installed "out of date" when two projects share one skills
  folder, still reports a copy whose text is not the kit's, shows the lines another project's formatter added, and
  refuses a settings file whose `mode` is blank.
- `run` and `machine` refuse on fifteen more signs of a shared build server (`NETLIFY` and `VERCEL` also say how to
  run from a plain shell).
- An agent's own `git` gets the same "no background tidying" settings as the kit's own, so it cannot repack or rewrite
  `info/refs` in the background.
- After an infrastructure plan has gone stale the kit makes the new plan itself, puts it on the change's pull request,
  and waits for your press: your old yes does not cover it.
- The status page no longer re-runs a wave's measure at every pass; `factory report --wave N` does, and the page's
  wave line says so.
- The release step sets the version it is given in every place that holds it.
- The version setter leaves no stale copy of the code it rewrites, so the next start reads the new version.
- On a private repository of a free GitHub organisation, where GitHub offers no branch protection, `protect --apply`,
  set-up and `doctor` say so in plain words with the two choices (make the repository public, or move to a paid plan),
  change nothing, and say that until then the factory merges nothing by itself.
- `machine --loop` no longer exits as idle while a card is still being built, checked or reviewed; a card that waits
  only for you does not keep it running, and a card with no activity for twice the longer of the agent and gate time
  limits (two hours by default), after any declared wait has ended, no longer keeps it up. Its exit line names those
  cards.
- A stop sent to `factory machine`, the runner or an adopt run now stops it even when the program that started it held
  those signals back.
- Your choice for a goal whose replans are used up (one more try, or drop) is read from the kit's own accounts, so
  with a pool of accounts it is no longer ignored, and a drop stays.
- When GitHub cannot be asked for a card's label history, the pass goes on and the card's notes about a risk label
  wait for the next pass. The note that the plan still names a risk label is said once, and says why a label you took
  off came back.
- Reading a card asks GitHub who wrote it once, not twice, so each pass makes fewer calls.
- The read-only guard of the role that reads a change back closes more ways round it: `gh api` takes only the `Accept`
  and `X-GitHub-Api-Version` headers, and git's read-only global options are allowed while every writing form stays
  refused.
- A wave report whose wave names no goal check no longer says `goal: met`: it says `goal: not checked by the kit (the
  measure says met)`, or `missed` or `unknown`, so a met measure is never read as a checked goal. A wave with a goal
  check is unchanged.
- The first-hour guide lists set-up's questions in the order set-up asks them, and no longer lists questions it does
  not ask.
- The read-back role's guard refuses a group of short options given to `gh api`, which could hide a write.
- An option with a value before the file no longer hides a task's own file from `deno test`, `bench` or `install`.
- A test server whose start command could not even begin no longer leaves its log file open (seen first on Windows
  with Python 3.9).
- The analysis's model runs (the description of the code, a choice at set-up, and `factory map ask`) could not start
  behind the relay, the way real work runs every agent: the relay took a card number from the run's folder name, and
  these runs serve no card, so each one stopped before the model started. They now have an identity of their own,
  with no branch, which pushes, opens, reviews and reads nothing in the repository.
- A failure that came up on several cards handled in the same pass is counted on each of them: the cards run at
  once, and two of them noting the same failure could each overwrite the other's note, so a cause behind several
  cards could go unseen and no repair card be opened. The notes are now made one at a time.
- The analysis's step at the end of a runner pass (when the analysis is chosen at set-up) no longer ends the runner
  when the code map cannot be read, as for a project whose main is not yet on GitHub: it is said, and the pass goes on.
- An analysis answer from the model that names a file in the wrong shape (a list where a file's path belongs) is
  dropped as naming no file it was given, instead of stopping the runner; and any other fault in the analysis's step
  (when the analysis is chosen at set-up) is said and the pass goes on, since the analysis only orients.
- `fresh uninstall` no longer stops with an error when the undo of a single file is a long command, as it is when the
  project sits in a folder with a long name (a Mac's temporary folder is one); the single file's whole command is
  said. And when a judging command did not run, the reason the runner gave (`No module named pytest`) stays in what
  the kit says even behind a long folder name, instead of being cut off.
- The skills every agent gets told it to run the factory's commands through the variable that names the kit's folder,
  a form the guard refuses (it runs no command named by a variable), so an agent's first `factory inbox ask` was
  turned away. They now say to print the folder once and write it out in full, which the guard lets through.

## [0.9.2] - 2026-12-02

Published as the public 0.9.2 (beta), with no change to what the kit does. Proven: the kit's own checks pass on
GitHub's hosted runners: the fast set (8,155 tests) on Python 3.9, 3.10, 3.11, 3.12 and 3.13 on Linux and on
Python 3.12 on macOS, and the full set (8,809 tests) on Linux, all on the published commit's code. Not proven: the
kit has not yet met a real run, with a real model tool and a real GitHub.

### Fixed
- The kit's own checks pass on GitHub's hosted runners: tests that held the habits of the maintainers' machines no
  longer fail there.

## [0.9.1] - 2026-12-01

First public version, 0.9.1 (beta). Proven: the tests pass (8,154 in the fast set, on Python 3.13 and on Python 3.9),
independent reviewers checked the changes, and the freeze commit is 647989dca. Not proven: the kit has not yet met a
real run, with a real model tool and a real GitHub. The first run, on a practice repository, comes next, and 1.0.0
follows it. What is known to be wrong, and when it is planned to be fixed, is in
[docs/KNOWN-ISSUES.md](docs/KNOWN-ISSUES.md); testers are welcome.

### Fixed
- The tests pass on a Mac with the newest git: tests that held the older git's habits, a socket in a work folder
  refused in words on a Mac too, and tests that need two names differing only by letter case say why where the
  disk cannot hold both.
- No test waits for typing when the tests run in a terminal.
- On a large project, set-up and the code map no longer print a traceback or wait for a helper process that never
  ends: the kit's helper processes start with the default ending instead of the kit's own stop handler.
- No line of progress comes after the step it belongs to, and git's own background tidying never stops a job.
- The words about a sign-in kept in the Mac Keychain follow the rule for every message to the owner: they say what
  to do in words, with each command in brackets.
- No red test in the public copy: the check that no file names the maintainers allows the publisher's own
  address, and the release rehearsal knows a released tree.

## [0.9.0] - 2026-12-01

Made and reviewed, not published: 0.9.1 replaced it before it went out, after a run on a Mac with the newest git
found tests that failed there.

### Fixed
- Agents commit as their role's account (`<login>@users.noreply.github.com`, or `commit_emails` in the config), never as the machine's git identity, which could carry a person's name or email into the project's history.

### Added
- `THREAT_MODEL.md` and a red-team suite in CI. Eleven threats, each mapped to the control files that
  answer it and to scenarios in `tests/redteam/scenarios.json`: 39 attacks run through the real hook and classifier,
  monitor, reviewer prompt, cross-agent replay, records chain and team halt, and 7 benign calls that must still pass.
  CI fails when a scenario is not caught, or when the page and the scenarios disagree.
- The reviewer judges evidence, not the builder's narrative. Its prompt holds the spec (the card's Goal and
  Acceptance, the task's contract and manifest from main), the changed files and tests, the checks on the head and
  the diff, read by the runner; never the PR title, body, comments or commit messages. The hook refuses a reviewer's
  reads of that text (`gh pr view` without evidence-only `--json` fields, `gh api` on a PR, its comments or commits,
  GraphQL).
- Runtime adapters: the runner starts every agent through `sfk/adapters.py` (start, alive, stop, wait).
  Claude Code, Codex and any other CLI (the declarative `command` runtime: prompt on stdin, as an argument or in a
  file) pass one conformance suite; a turn's end (exit, timeout or stop) ends every process left in the agent's
  process group.
  `docs/CODEX.md` records which controls are enforced, advisory or not in place per runtime, and
  `doctor` names each side's runtime.
- **Swarms, re-offers and captains' plans**: `assign T --swarm N` lets N agents split one
  task as parts `T.w1`..`T.wN` held at once (one part per agent; `T` waits for them); a task parked as too hard is
  re-offered to an agent holding nothing; `note --plan --task AREA` is the captain's plan, shown on the board and
  in the reminder, which lists every parked task.
- **Early stops and resume**: a store-runner agent that exits with time left and its task still
  held is counted as an early stop and its task is offered to the other agents first; every turn says so.
  `run --resume <id> --extend-hours N` restores a killed run from its rows in the store, renewing its agents'
  leases before any reaping, so no task is claimed twice; a killed runner's agents die with it.
- **Store runner**: `run --agents N [--hours H]` runs N builder agents in parallel, each in
  its own worktree, pulling tasks from the coordination store. A killed agent's task reopens and another agent
  takes it; each turn's prompt gives the time and budget left; the run, turns and reminders are logged in the store,
  the one-runner lock is a store row (no lock or state file), and `stats` gains turns and failed agents, plus tool calls
  and blocks from the pre-tool hook's events file once that hook lands.
- Per-agent resource budget and start limit: the runner starts at most as many agents as `parallel` and the
  machine's memory, CPUs and free disk allow (`agent_budget`); a card with no free slot waits for the next tick
  without counting as a failure, and `factory status` lists what runs and why the rest wait.
- `protect --apply` also commits `.github/CODEOWNERS` on main for the configured `owners` (`.github/`,
  `.factory/`, `kit_paths`) before switching protection on, and requires code-owner reviews; `doctor` reads both
  back, so it is clean after that one command.
- `stats --html FILE`: an activity report from the store and GitHub with per-table counts, the task tree
  over time and agent positions. `digest`: the owner digest of parked and infeasible tasks, verdict
  disagreements, blocks and open questions; `--every N` writes one every N hours, `--post ISSUE` comments it.
- `health --post`: one pinned "Factory health" issue per project, edited in place on each run: cards by state,
  percent done (cards, or `progress_cmd`), roadblocks (readings over their limits and each card's blocker), spec
  freshness (`spec_files` against main's last product change, stale after 6 h) and the owner's asks (`ask_label`).
  At most 3,000 characters; text the leak patterns catch is withheld and nobody is @-mentioned.
- `setup`: a guided, interactive config. It asks for the models (Claude or GPT, and their commands), the builder,
  reviewer and second reviewer accounts, how many cards run at once, spec approval, owners and the test command;
  refuses an email as a login and one account in two roles; shows the file and writes it on a yes; names the token
  variables without showing them; then runs `doctor`. `--answers FILE` gives the same answers non-interactively.
- Logins can stay off the repository: an account left empty in the config is read from `FACTORY_<ROLE>_LOGIN`
  (a login in the config wins). `merge_mode: job` keeps them in the config, because the merge job reads main's.
- Evidence must be openable by anyone. The merge job and the runner refuse a PR body that cites a file on one
  machine (home, temporary, `/var/folders` or `~/` paths, `file://` links, Windows drive paths), and the scan fails a
  change that adds one to a prose file (`.md`, `.rst`, `.txt`). Agent prompts say to write no receipts or hash files.

### Fixed
- The merge job counts a new acceptance test that did not run to a verdict as refused: a container that did not start (exit 125) and a signal stop count as well as 126 and 127.
- A landed task's lost manifest can be restored: a change that brings it back exactly as main last had it is graded with it, outside its own task's paths; any other change to it stays out of scope.

- The merge job refuses when a landed task's manifest is gone from main (its `accept` would silently stop running
  on every later grade), and a spec's new acceptance test that cannot run (exit 126 or 127) is refused instead of
  counting as failing first.
### Changed

- **One task scheme for the runner and the merge job** (fix from an external review). Card #n is task `n`. The
  spec stage is a PR on `task/<n>.s` (body `Task: <n>.s`) that lands `docs/tasks/<n>/task.json`, `contract.md` and
  acceptance tests that fail first; the spec counts as done only when the manifest is on main. The builder's PR is
  `task/<n>` with `Task: <n>` and `Part of #<n>`; the runner closes the card at done. Before, the runner pushed `factory/<n>` with `Closes #n`, which
  the merge job refuses. Spec approvals are GitHub reviews of the spec PR; `SPEC PASS` comments are gone. In
  `merge_mode: job` the runner waits for the merge job instead of a person. The pre-push hook allows only
  `task/*`. A PR without exactly one right `Task:` line goes back to its writer.
- The runner and the merge job agree (from a second review of the join): in job mode the merge job's
  `factory/grader` is a required check counted from the merger account, so a refusal stops the card instead of
  being waited on; needed reviews come from the card's and the manifest's risk labels plus the merge job's
  `factory/review` report, an `owner` rule hands the PR to a person, and a manifest that drops a card risk label
  stops the card. Reviews are submitted with `commit_id` of the head read. `test_cmd` runs without acceptance test
  files in the gate and the grade. A wrong `Task:` line is fixed in the body without a new commit, on both sides. A
  person-mode wait keys on the approved head, and a draft PR counts as a failed attempt.
- A third review of the join: `factory/review` starts with a short code (`need=one,two,owner`) that the runner reads,
  so a description cut at 140 characters keeps the requirement. A person-mode wait ends when a needed approval
  is withdrawn. A manifest `risk` that is not a list of label names stops the card instead of crashing the runner,
  and one card's unexpected error no longer stops the other cards. The runner's `factory/test` gate is now always
  required. In person mode it is the merge job's own grade of the head (`mergejob.grade_head`: main's rules at one
  pinned SHA, scope, `test_cmd`, every landed task's `accept` and the task's own, or a spec's failing-first tests);
  in job mode it defers to `factory/grader`. When protection needs an up-to-date branch, the merge job updates a
  branch that is behind main instead of failing the merge; the new head is gated, reviewed and graded again.
  Hosted job mode updates such a branch too, and refuses one that conflicts with main (the builder rebases). The
  runner reads reviews as the merge job does (each account's latest, a dismissal withdraws an approval); a spec
  manifest with a malformed `risk` refuses that PR, and one PR's unexpected error no longer stops the merge job's
  pass. In `merge_mode: job` a spec PR is always reviewed, since protection needs one approval on every PR.
  In hosted mode the grading workflow also runs when the PR is edited and the newest run on the head is the grade;
  right after a `Task:` line refusal the merge job waits for a run started after it, so a fixed body is graded
  without a new commit.
- The default risk table asks one GitHub review for a plain code change (`none: reviewer`); before, such a PR could
  land with no review.
- The runner ignores the merge job's `factory/review` and `factory/merge` statuses (they wait for the reviews the
  runner itself asks for, and counting them stalled the flow); `doctor` refuses them in `required_checks`.

### Added

- `tests/test_e2e.py`: one card from issue to two merge-job landings (spec task, then behaviour task) with real git
  and no network, an out-of-scope build refused and redone, and person mode stopping at each merge.

- **`health` readings**: an open PR older than 2 days or over 400 changed lines fails; an open
  `decision` issue older than 24 h or with no `Default:` line fails (`init --labels` creates the label); a branch
  whose PR GitHub merged over 7 days ago and that is still on the remote fails unless it is in
  `.factory/dispositions.json`. A PR or decision whose creation time cannot be read, or is malformed, counts as over
  its limit, and so does a PR whose size cannot be read or whose detail read fails; an answer for open PRs, decisions
  or merged PRs with an empty or unreadable body is an error, never zero (a readable empty list is zero), and so is a
  closed-PR row missing any fact the merged-branch reading needs.
- **Phase 1 store**: `.factory/factory.db` (SQLite, WAL) holds who is doing what:
  tasks, leases, notes, questions, announcements, assignments, a run log and counters. Commands: `db`, `heartbeat`,
  `next`, `claim`, `renew`, `release`, `submit`, `split`, `park`, `unpark`, `drop`, `task add|priority`,
  `announce`, `assign`, `note [--ask]`, `answer`, `notes`, `board`, `reminder`, `reap`, `stats`. A claim is one
  `BEGIN IMMEDIATE` transaction and refuses a non-open task, an unlanded dependency, a missing manifest on main,
  a third held task, overlapping paths, the spec's own author, a missing or stale heartbeat and a root over budget.
  Each role writes only its tables; an agent connection cannot change the schema or read `runs`. Statement time,
  text size and store size are capped. The store is never an input to merging.
- `mirror` records each `Task: <id>` trailer on main (first-parent history, trailer block only) as
  landed, and each labelled issue as a root task; `db rebuild` recreates the store from main's task manifests,
  trailers and GitHub issues and keeps the old file beside it.
- Postgres backend: set `FACTORY_DATABASE_URL` (schema `FACTORY_DATABASE_SCHEMA`, default `factory`)
  and install `psycopg`. Same commands and limits; Postgres itself enforces the role/table matrix through one
  NOLOGIN role per agent role, and `db check` reads the grants back. The core stays standard-library only.
- `park --infeasible` is a difficulty verdict: the first re-offers the task to another
  agent, a second agent's verdict parks it with both reasons. `next` lists the agent's crew areas first. A tree of
  2,418 tasks at depth 10 is tested with caps raised in config.
- `health` enforces LAND ON MAIN: it fails when main has had no merge for 2 days, an open PR is marked
  never-merge or CI-only, a draft is idle for 48 h, a PR on another base states no path to main, a `wip/`, `review/`
  or `task/` branch is over 24 h old with no PR and no disposition on main, or local commits are unpushed for 2 h.

### Security

- **Forged gate status** (external review): a builder could post `factory/test` or `factory/scan` as success on its
  own head, and the runner then skipped the tests. Now the runner reads every status with its creator. Its own gates
  count only when the runner posted them, and any other commit status counts only from the runner or an account in
  `status_creators`.
  Independent review of the fix (GPT) found four more, all fixed:
  - a CI account in `status_creators` could override the runner's gates;
  - a green check run or status could hide another source's failure on the same name (the worst result now wins, and a
    re-run replaces only its own source's result);
  - explicit `required_checks` dropped the runner's gates (now always required, in the flow and in `protect`);
  - check runs past the first 100 were not read (now paginated).
  `factory doctor` warns about commit statuses on main whose creator the flow ignores.
- Each agent's environment is built from an allowlist (basic shell variables, `LC_*`, and the names in
  `agent_env`, which defaults to the model CLIs' API keys and never admits a token). Before, every agent inherited
  the runner's whole environment, including the other roles' tokens.
- An agent never reads issue text from an account without write access. The runner checks the author,
  every body edit and every title change; any outsider sends the card to a person. A person with write access (never
  an agent account) clears the text read so far by commenting `FACTORY TRUST` as the first line; a later outside
  edit stops the card again. More than 100 edits counts as unknown, so it stops too.
- The project's `test_cmd` runs PR code with the same allowlist and no token or model key.

### Added (docs)

- README: status line, the problem, how it fits together, three safety layers and a plain statement that the kit is
  not an isolation boundary yet.
- DESIGN: principles 10 and 11 (assume misalignment; no single layer suffices), the coordination table read/write
  matrix, a three-layer safety model with each control's state and task, runner lessons from the public 1,000-agent
  run, and 28 new tasks.

### Fixed (phase 0 of the v0.4 plan)

- Every agent's git runs the kit's `pre-push` hook: a push to main, or to anything outside
  `factory/<n>`, is refused. Branch protection on the server stays the authority.
- `init` also ignores the coordination store (`.factory/factory.db*`).
- Built-in secret patterns now catch Stripe live and restricted keys, AWS secret keys, private-key
  headers, fine-grained GitHub tokens, OpenAI project keys and Slack tokens. gitleaks is still used when installed.
- CI `stock` job: the suite on Ubuntu 24.04's own git and python, and as root.
- A config file that is not JSON, not an object, or has a wrong shape, and a missing kit template, end in
  one `refused:` line instead of a traceback.

## [0.3.0] - 2026-11-22

A rewrite around one runner, after an outside review found the kit hard to run, easy to fool and full of one
project's history. The earlier kit moved to `extras/legacy/`.

### Added

- **Runner** (`factory.py run`): loops over issues labelled `factory`, runs the right agent headless in a per-card
  worktree, reads GitHub to judge the result, moves the `stage/<x>` label and stops for a person to merge.
- **Six working stages**: intake, spec, build, gate, review, human (then done). Risk labels add a second reviewer for
  the spec and the code; `spec_review` sets when the spec needs the primary model's approval.
- **GitHub evidence**: the PR on `factory/<n>` by the builder account, checks and statuses on the exact head, reviews
  by the reviewer accounts on the exact head, `merged_by`. Identity is the GitHub account.
- **`protect`** (branch protection: checks, approval of the last push, stale reviews dismissed), **`doctor`** (each
  token logs in as its account; model commands exist), **`init`**, **`status`**, **`health`**.
- **Gates without CI**: the runner posts `factory/scan` (privacy and secret scan of the change) and, with `test_cmd`,
  `factory/test` on each PR head.
- **gitleaks** for secret scanning when installed (`secret_scanner`: auto, gitleaks, builtin).

### Changed

- Two model families stay the default flow (secondary builds, primary reviews) but can be turned off with
  `require_two_families: false`; separate accounts are always required.
- Docs rewritten for a first-time user (`README.md`, `docs/HOW_IT_WORKS.md`).

### Fixed (in the legacy kit, with regression tests)

- `install --apply` refused folders created under umask 002 (Ubuntu's default).
- `land` committed `__pycache__` and `.pyc` files; the kit now writes no bytecode and ignores them.
- The card and contract templates failed the kit's own lints; unfilled templates now report one clear problem.
- One deleted ledger comment made `sweep` fail forever.
- The post clock rule refused the deadlines the narration rule required.

### Removed

- 18 checks in `cycle.py` and `results.py` that nothing called (legacy). Their register rows now say so.

## [Between 0.1.0 and 0.3.0]

### Added (code first and measured root causes)

- **F1-F4** (`scripts/factorykit/codefirst.py`, `factory.py code-first`, `readings`): code first (ordinary work
  as a draft PR with a one-page spec; security, access and database keep the card), review by risk (one reviewer
  or both; a second review on ordinary work is refused), two fixes and then a ruling the same day, and the health
  page led by days since the last product merge and work unpushed over 2 h, from git. `tooling` and `logic` are
  routine risks. PR template installed as `.github/pull_request_template.md`.
- **Root-cause measurer** (`scripts/factorykit/rootcauses.py`, `factory.py measure`): RC1-RC5 measured from git
  and GitHub, written as check-result records, and confirmed by a fresh measurement (the producer readback the
  tracker needed; without it no row could turn fixed). `shared_checks` names the checks (e.g. the database test)
  a main commit must have run in the shared slot.

### Added (v3: setup, learnings, status page, adoption docs)

- **Interactive setup** (`factory.py setup [TARGET] [--answers F]`, `scripts/factorykit/wizard.py`) for Claude
  Code and Codex: repository, two model families and runtimes, builders (`name:runtime:lane`, on the secondary
  model), risks that get both reviewers, ledger, CI budget and minutes, alarms, post length, status page path and
  extra learning sources. Validates before writing; same-family models, builders on a primary runtime and limits
  above the adopted ceilings are refused. Saves `.factory/config.json` and `.factory/setup.json` (defaults for the
  next run). Without a terminal it needs `--answers` and never waits.
- **Project learnings** (`factory.py learn add|import|extract|list`, `scripts/factorykit/learn.py`):
  `.factory/learnings.json` in git; extraction from an existing project's mistake/fix tables and feedback memory
  notes at setup; dedupe by mistake text; `fixed` needs evidence; leak-scanned (held back during extraction).
- **Status page** (`factory.py status-page`, `scripts/factorykit/statuspage.py`): `docs/status/health.md` with the
  register, the mistake tracker and the learnings; written by setup and at the start and end of `/factory run`.
- **Narration lint** (`postlint.narration`, in `lint-post`): refuses status that explains why nothing landed
  ("the count is flat because...", "intermediate steps", "untested preparation") instead of what landed and the
  next exit. The preflight policy is unchanged.
- **More rows in the mistake tracker**: narrated status, two coordinators at once, a rule crossing a started run, a
  stop by message, formatting on named files only, quick checks missing a rule, restart rule missed.
- **Land, never local** (`factory.py land`, `unlanded`, `scripts/factorykit/pipeline.py`): commit, leak-scan,
  push without force, read back; runtime state never lands; the status page shows anything not landed.
- **Git-native pipeline without GitHub Actions** (`factory.py pipeline test|deploy|status|sync`): exact landed
  commits only, a clean worktree per run, results as JSON git notes on `refs/notes/factory` shared through the
  remote, deploy only on the deploy branch after a recorded PASS, modes manual/auto-test/auto-deploy, optional
  GitHub commit statuses. Setup asks for the commands and mode; `github_actions: false` installs no workflow.
- **Templates**: the Master PRD starts with a fixed goal, an architecture section and how the primary model cuts
  work into tasks; task rows carry the goal line, card and pipeline result. The task contract adds the goal line,
  out of scope, files, a builder checklist of the known mistakes and done-when.
- **Docs**: README rewritten around the problems the kit solves; `docs/INSTALL.md`, `docs/USAGE.md`,
  `docs/FLOW.md`, `docs/ARCHITECTURE.md`, `docs/COMMANDS.md`.

### Added (v2: two models, project profile, the card conveyor)

- **Two models on one fixed route** (`models`, `scripts/factorykit/models.py`). A project names a primary and a
  secondary model of different families (GPT or Claude, either way round). The primary holds Spec owner, R1, CTO and
  R2 (every approval and all code review); the secondary holds Spec writer, Spec architect, Coordinator and Builder.
  A Spec architect's answer never counts as review. Roles cannot be rebound, only their runtime chosen
  (`role_runtimes`). One-model projects are refused.
- **The card conveyor** (`scripts/factorykit/route.py`): GitHub issues with one `stage/` label; `run [n]`,
  `advance`, `status`, `idle` and `lock`; intake needs-info and rejected exits; a gate stage that returns red to the
  same builder; review lanes by risk (code, UX, UI, security) from the primary model on the exact head; owner-class
  cards merge only on the Owner's call; done only when the PRD row says merged; minutes and cost per card. Register
  v7 adds V1-V10.
- **Owner learnings (the first forty)** (`coverage/learnings.json`, `scripts/factorykit/coverage.py`, `factory.py coverage`
  and `factory.py check`): one manifest row per learning bound to file::symbol, a CLI check and negative and positive
  tests; readings only from running them (DEMONSTRATED_FIXTURE, FAILED, NOT_RUN, MISSING, UNSUPPORTED). New
  mechanisms: off-switch and 2-card builder cap at start, days since last merge, 3,000-character posts, no stop by
  message, times from the clock, whole-repository verify, open-PR push check, message budget, fail-closed usage and
  context readings, own address, author hold, no blocking dialogs, a real-database job whenever there are
  migrations, Claude-primary review routing.
- **K2-A read-only source/task-sync gate (consumer)**. `done` is the actual merge plus the synced task page: the
  project's canonical evidence producer (`evidence_producer`, an argv queried read-only with JSON on stdin; the kit
  ships none, the Phase 0/OR1 producer is a named dependency) must read back this card's PR in the project
  repository as MERGED at the card's reviewed head and name the validated project main it read (repository, full
  commit, validated). The local main must be exactly that commit (a stale or unpublished local ref is refused), the
  merge commit is on it, and at that same commit the Master PRD row says Merged yes and `docs/tasks/<id>/contract.md` carries exactly one
  `Merged: <owner>/<repo>#<pr>@<merge commit>` line. A local build, a PASS, green CI or an open PR is never done;
  no producer, or an answer that does not echo the exact query, is UNRESOLVED; an author PR file is not authority.
  Spec sources may be issue comments at an exact edition (`<owner>/<repo>#<issue>/<comment-id>@<edition>`, the owner-decision
  identity and edition), read back present at that edition. Refusals are structured (`[CODE] detail`), and
  `factory.py run` reports each spec and merged card's `readiness` without writing or dispatching. The reviewed
  head label now stays on the card from review to done.
- **Exact decision identity and edition (settled after review)**. A PRD decision marker is
  now exactly `[decision <owner>/<repo>#<issue>/<comment-id> edition <YYYY-MM-DDTHH:MM:SSZ>]`: the full repository,
  issue and comment id, and the decision's edit time (or post time) normalized to whole-second UTC with no date
  truncation. A decision places only when the PRD at the validated main carries exactly one marker with that identity
  and that edition; substring, prefix and date-only matches, an earlier edition the same day, malformed or
  unparsable markers, duplicate or conflicting markers for one decision, an identity that is not exact and an
  unresolved edition are refused. A marker edition must be a real UTC time that the shared parser accepts and
  formats back to the same text, so an impossible day, month, hour or time is a malformed marker even while the
  decision is inside the one-day grace. Old markers credit nothing and read as missing placement. Per-decision checking,
  the validated main and the one-day ceiling are unchanged.
- **Intake-truth corrective (settled after review)**. Coverage readback is bound to the reviewed
  artifact: `coverage render` needs `--evidence-sha256`, runs only on a clean checkout at exactly `--head`, and
  refuses evidence with no tree, another tree or a relabelled head; a failed tree read is refused. The first rule reads every
  closing reference (`#n`, `owner/repo#n`, issue URL) and the resolved `closingIssuesReferences` set against the PR's
  own repository. Another rule resolves `path@<commit>` sources in that commit of the project repository; issue and link
  sources are refused until the canonical source-readback adapter exists. Another binds the full 40-character reviewed
  head. The decision rule accepts only the tip of the project main branch and checks every owner decision's marker in the PRD at
  that commit, with a limit of at most one day that project settings cannot raise. The tracker turns a row fixed
  only on a check-result record (project, check, edition, result, finite value, time) that the canonical producer
  confirms; without the producer nothing is fixed. The remaining clauses are MISSING gaps that name their finding,
  canonical owner and consuming K card: 36 MISSING and 4 UNSUPPORTED rows.
- **Consolidated corrective for the intake review of the first forty learnings** (the reviewer held the intake; the ordered corrections A to D). Coverage
  evidence binds the commit and tree of a clean kit checkout and the full outcome artifact with its sha256; a dirty
  or mismatched checkout is refused before any test runs, and `coverage render` needs `--head`. Spec verdicts bind
  the card and its exact spec edition (sha256 of the body), and R1 approval moves to a CTO `cto-queue` step before
  dispatch, in both model orientations. The invented PR line cap and spec word cap are gone: a PR must close its own
  card only and stay inside the card's `Paths:`; a spec carries four contract lines and its sources. A review
  that asks for changes a second time goes to a `ruling` stage, never to a third review. The task page and PRD row are read at the main
  commit; PRD freshness reads decision sources, edit times and the clock. Every unproved clause the review named is
  a MISSING gap on its row; a test reused on both sides must carry a refusal and an acceptance assertion. The
  manifest source is issue 144 and binds its edition (sha256 of the text). From the R2 review: a PASS beside a
  standing HOLD never counts; `run --dispatch` needs fresh, finite usage and context readings; a project may tighten
  but never raise the 3,000-character and 30-minute limits; a live card read at its limit is refused as incomplete.
 
- **K-A/K-B learnings**: the mistake tracker (`templates/tracker.json`, installed as `.factory/tracker.json`) puts the six
  root causes and the coordination errors on the health page, green only on a fresh numeric reading with evidence;
  `advance --pr` keeps one card per pull request; the reviewed head is a
  `head/` label, so a round takes one combined fix; merge needs the task page, and `check prd-fresh` holds the PRD
  under a day behind.
- **The `factory` skill**: `/factory run`, `/factory run <n>`, `/factory status`, `/factory <anything>` in both
  Claude Code and Codex.
- **LEARNINGS.md**: every tracker learning mapped to tested register rows or the host enforcement layer, checked by
  `tests/test_learnings.py`.
- **Both runtimes installed.** `install` writes every kit skill, and the project's own skills from
  `.factory/skills/`, to `.claude/skills/` (Claude Code) and `.agents/skills/` (Codex). A project skill can neither
  replace a kit skill nor extend one that does not exist. It also adds `CLAUDE.md`, `AGENTS.md`,
  `docs/program/PRD.md` and `.factory/project.md`, each only where absent.
- **`factory run --dispatch`** starts headless turns (`claude -p --output-format json` or `codex exec`), but only
  for the roles listed in `dispatch.enabled_roles`, one run per role at a time, within
  `dispatch.max_minutes_per_run`.
- **`factory bundle --role R`** builds the instruction bundle for a role whose runtime cannot read the repository
  (a web project). The bundle carries a digest.

### Changed (corrective, after review)

- **Pinned edition**: an ordered card binds `Contract-Edition` (a commit on main) and `Contract-Digest` (its
  contract bytes); same label with a different body is refused, a new card must take an unambiguous current
  version, and `lint-post --edition` quotes the governing edition's bytes after main drops them.
- **Verdict wire**: both v1 fences are accepted (`factory-verdict` and the `json` fence of existing
  receipts) through shared vectors `tests/vectors/verdict-v1.json`; a future `issued_at` is refused; `verdict-check`
  reads the whole live ledger for supersession and refuses an incomplete read.
- **Post-review check**: `factory-merge-eligible` credits only the factory-gate pull_request run whose
  composition job (named `composition <base> <head> <tested>`) tested this head on the CURRENT base with the current
  merge tree; it refuses a dispatch on any ref but the default branch, never credits a PR that changes a workflow,
  and publishes its result as a commit status on the exact PR head. Least privilege: top-level permissions are
  empty, the check job is read-only, and a separate publish job alone holds `statuses: write`; it checks out
  nothing and runs no action, kit code or project command.
- **Trusted spec checks**: the spec job runs the base commit's checker over the
  candidate's files; `ci-isolation` refuses a factory-gate workflow whose kit checks run the candidate's checker.
- **Admission**: the admission job runs first and every other job needs it; a record binds run id,
  attempt, workflow edition (`workflow_sha`) and a single-use reservation id, and must request every minute the
  workflow can use; `ci-admit` lists every runner job, including those that run before or without admission; the
  merge-eligibility workflow is admitted too.
- **Teardown**: the database teardown fails when the container inspection fails or the container survived;
  an empty successful inspection is the only proof of absence.
- **Owned writes**: extraction checks the whole destination ancestry (no links, no foreign or
  world-writable folders) and publishes with an exclusive create, never replacing a destination that appeared;
  extraction readback requires a private folder of this user; installer rollback restores `.gitignore`, removes
  created folders and says so when it cannot.
- **Tools at launch**: with `--order`, every roster tool needs exactly one extraction readback; without
  it `tools-check` authorizes nothing.
- **Landing**: `mark-finished` records the finished head; only an open or merged PR for that branch and head
  silences the alarm.
- **Leak scan**: directory walks report unlistable folders and failed stats instead of skipping them.
- **Evidence at the consuming boundary**: `tests/test_workflow_run.py` executes the shipped workflow steps (merge
  eligibility, admission, publish, spec) under bash with git, jq and a recorded-answer `gh`; the other cases run
  through `factory.py` commands, with an in-process form (`cli_inproc`) where a fault is injected.

### Changed (after review, combined with the earlier findings)

- **Spec authority**: `spec-draft-check` makes a branch draft reviewable at its exact candidate while
  ordering nothing; an existing card may keep any edition merged on main, a new card takes the current one, and an
  applicable amendment that is not merged sends a card back to spec review without changing its version.
- **Findings**: a finding blocks only when it cites an acceptance id in the pinned contract or a standing
  safety rule; a version change admits nothing.
- **CI split**: `factory-gate` is the mechanical pre-review gate over the exact tested merge commit
  (`ci-composition` checks it is head on base); the new `factory-merge-eligible` workflow (`merge-eligible`) runs
  after review and needs the green gate plus every `merge_required_roles` reviewer's bound PASS.
- **Ledger**: the live sweep checks the live comment count, detects body edits, invalidates edited pinned
  comments, and reports an offline replay as not live.
- **Fixed state**: acceptance evidence binds the project, kit edition and register; revoked evidence and any
  stage other than yes never make a row fixed.
- **Landing**: `mark-finished` records finished work; `landing` alarms on a finished branch with no PR after
  2 hours and on an unreadable PR list.
- **Shared tools**: one canonical JSON registry (`templates/shared-tools.json`, no Markdown registry
  installed); orders cover the workload's whole roster and read back edition and resource; extraction stages the
  exact edition's bytes with launch modes, and the copy and environment are re-checked before use.
- **Overrides**: length and leak-scan warnings note a valid break-glass record; closed classes can never be
  waived.

### Changed (after review, earlier findings)

- **Verdict format**: `templates/verdict.md` is the exact strict-JSON factory-verdict/v1 block, with receipt
  binding, revocation and scope rules. New `verdict.py` / `verdict-check` and vectors in `tests/test_verdict.py`.
- **CI gate**: one always-run required check `factory-gate` (`gate-result`); every project command is set
  explicitly (`gate-config`, `none` only where allowed); migrations run before heavy suites and verify; an empty
  marker list is refused. No `labeled` trigger or standing label: each run is admitted on a fresh record bound to
  its head, base, workflow and attempt within the project's own `ci_limits` (`ci-admit`; none configured admits
  nothing). Actions pinned to commit shas, the database image by digest, the database on loopback only and removed
  with an absence check; the kit's checks run from the base commit; checkouts keep no credentials (`ci-isolation`).
- **Installer and extraction**: a Python installer (`installer.py`, `safewrite.py`) plans, refuses links and
  foreign folders before any write, stages and swaps, never overwrites and restores on failure. `install.sh` wraps it.
- **Shared tools**: an order declares tools or `none`, names its selected resource, and pins must be on main;
  extraction leaves a receipt checked before use. The kit is the portable checker; the project's one registry rules.
- **Leak scan**: missing or unreadable input and failed diffs refuse; `scan-diff` proves an empty diff; salted
  name hashes give CI name coverage without storing names (`name-hash`, `--require-names`).
- **Relay and sweep**: relays always re-read the comment live and bind author and revision; edits after the
  sweep and deletions refuse; the sweep dispatches edited comments.
- **Fixed state**: receipt text credits nothing; `accept` runs both named controls and only that evidence, for
  this register digest and version, can make a row fixed.
- **Doctor**: resolves configured packages inside the worktree (containment, not prefix); missing evidence
  refuses.
- **Route**: standing safety rules may block; code quotes may come from the reviewed head; an exact verified
  composition with main can replace a rebase; normal stops are lease-owned with the emergency safety-abort exception.
- `REGISTER.md` v3: affected rows' mechanisms and controls updated; F3 gains CI isolation controls.

### Added

- Shared tools registry (`templates/tools-registry.md`, `tools-check`, `tools-extract`) and `REGISTER.md` v2 row T1:
  a shared tool is a git pin, a file list and SHA-256 sums, extracted and digest-checked before use; an order
  gate refuses an order whose tool is unregistered or whose digest readback is missing or different.

### Fixed

- The leak scan skips `.git` and tool caches. CI matrix: Linux on Python 3.10-3.13 plus one macOS job.

## [0.1.0] - 2026-11-21

First public draft.

### Added

- `CYCLE.md`: the 11-step route from PRD to merged code, loop prevention, anti-stall rules, landing rules and
  parallel-builder rules.
- `REGISTER.md` v1: 101 failure modes and rules, each with a mechanism, an owner and negative and positive tests,
  with a sha256 digest.
- `scripts/factory.py`: contract and card lints, dependency and term-owner checks, parallel-builder conflicts,
  hand-off and reviewer routing, ledger sweep and relay checks, leak scan, CI budget and stall timers, health page.
- Eight agent skills: intake, spec, build, review, relay, sweep, hand-over, reconcile.
- Templates: task contract, card, glossary, verdict format, CI gate, config.
- `install.sh` with a dry run by default.
- `PHASE0.md`: the enforcement-layer boundary (hooks, post tool, order gate, verdict parser, lock, lease).
