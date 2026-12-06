# What each file of the core is for

> **Kilburn**: From functional spec to finished software.

**What this page is.** It gets you one line for each file of Kilburn's code, by the step of the process that needs it.

**Who it is for.** The maintainer, and an engineer reading the code for the first time.

**How to find a thing.** Go to the group of the step you are working on in the contents; every file is named here exactly once.

## Contents

- [The process, in order](#the-process-in-order)
- [Beside the core: adopting an existing project](#beside-the-core-adopting-an-existing-project)
- [Beside the core: the kit maintainers' own tools](#beside-the-core-the-kit-maintainers-own-tools)
- [Beside the core: the first hour](#beside-the-core-the-first-hour)
- [Beside the core: the code map](#beside-the-core-the-code-map)
- [Beside the core: asking a built code map](#beside-the-core-asking-a-built-code-map)
- [Beside the core: the language readers](#beside-the-core-the-language-readers)
- [Beside the core: the team's own packs](#beside-the-core-the-teams-own-packs)
- [Beside the core: helping to write a plan](#beside-the-core-helping-to-write-a-plan)
- [Beside the core: what reports](#beside-the-core-what-reports)
- [Beside the core: the maintainers' release commands](#beside-the-core-the-maintainers-release-commands)
- [Beside the core: what an agent is told](#beside-the-core-what-an-agent-is-told)
- [Beside the core: the command line](#beside-the-core-the-command-line)
- [Beside the core: the managing layer](#beside-the-core-the-managing-layer)
- [Beside the core: the inbox](#beside-the-core-the-inbox)
- [Beside the core: asking a model tool for its levels](#beside-the-core-asking-a-model-tool-for-its-levels)
- [Beside the core: the analysis of the code](#beside-the-core-the-analysis-of-the-code)
- [Beside the core: infrastructure](#beside-the-core-infrastructure)
- [Beside the core: the pace of work](#beside-the-core-the-pace-of-work)
- [Beside the core: work that goes in circles](#beside-the-core-work-that-goes-in-circles)
- [Beside the core: guarding set-up](#beside-the-core-guarding-set-up)
- [Beside the core: the shapes of secrets](#beside-the-core-the-shapes-of-secrets)
- [Beside the core: protecting a branch that has rules already](#beside-the-core-protecting-a-branch-that-has-rules-already)
- [Beside the core: taking over an existing project](#beside-the-core-taking-over-an-existing-project)
- [Beside the core: the first day through a chat](#beside-the-core-the-first-day-through-a-chat)
- [Beside the core: reports of what the factory did](#beside-the-core-reports-of-what-the-factory-did)
- [Beside the core: reading dependency specifications](#beside-the-core-reading-dependency-specifications)
- [Beside the core: the brief](#beside-the-core-the-brief)
- [Beside the core: what the guard judges of an agent's code](#beside-the-core-what-the-guard-judges-of-an-agents-code)
- [Beside the core: a review's blocker lines](#beside-the-core-a-reviews-blocker-lines)
- [Beside the core: opening a plan change](#beside-the-core-opening-a-plan-change)
- [Beside the core: the computer the kit runs on](#beside-the-core-the-computer-the-kit-runs-on)
- [Beside the core: the search of names in pieces](#beside-the-core-the-search-of-names-in-pieces)
- [Beside the core: what decides a line of a plan](#beside-the-core-what-decides-a-line-of-a-plan)
- [Beside the core: the published version](#beside-the-core-the-published-version)
- [Beside the core: the kit's own rerun of the tests](#beside-the-core-the-kits-own-rerun-of-the-tests)
- [Beside the core: the builder's read-back](#beside-the-core-the-builders-read-back)
- [Beside the core: the independent goal check](#beside-the-core-the-independent-goal-check)
- [Beside the core: words about evidence](#beside-the-core-words-about-evidence)
- [Beside the core: what set-up asks about the project](#beside-the-core-what-set-up-asks-about-the-project)
- [Beside the core: proposing lessons](#beside-the-core-proposing-lessons)
- [Beside the core: the proof of the hidden checks](#beside-the-core-the-proof-of-the-hidden-checks)

One line for each file of `scripts/factory.py`, `scripts/sfk/` and (beside the core) every package under `scripts/`: the step of the agreed process that needs it. No
line counts are written here, so this cannot go stale by a number. `tests/test_modules_doc.py` holds it to the folder:
every file is named here exactly once, and no name here is missing from the folder. A file that no step needs is
removed, and its line with it.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

## The process, in order

**Set-up**

- `scripts/factory.py`: the command line; every step below is a command of it.
- `__init__.py`: marks the folder as the package; it holds the version.
- `common.py`: the settings and their defaults, the clock, the one way to run a program, the errors every file shares.
- `goal.py`: the verdict of a wave's goal check, `verified`, `failed` or `awaiting evidence`, from the facts of the goal's journey and of its deliberately wrong control on the delivered version.
- `github.py`: the one way to talk to GitHub (through `gh`), for the runner and for the machine.
- `words.py`: the three-sentence form of every message to the owner (what happened, what it means, what to do).
- `services.py`: how a secret reaches the one outside service that needs it, and never an agent.

**Plan**

- `pack.py`: packs in the core: the change that carries a team's own pack, what the merge job screens, what the owner reads on the page before a pack lands, and the checks and proofs of a pack's parts (its profiles and their canaries, servers, skills, conventions and closed paths); the packs themselves are read by `scripts/teampack/`.
- `plan.py`: the plan command: the plan files are checked and opened as a pull request the owner approves, with the refusal of a project's own master document in the way, of an acceptance line nobody could see happen and of a risky path with no risk mark.
- `functional.py`: the plan check's guard for a functional specification: its ids must have been made after its last change.
- `trace.py`: the trace from each requirement of a functional spec to the code it touches, checked when the plan is, with the check that a missing-part note says something.
- `scope.py`: what a task may not name: a size far from the lines it names, too many areas, a path the team closed.
- `limits.py`: the principles a wave must respect, as numbers the check can read.
- `leftovers.py`: the agents and containers a runner that died left running, written down while they run and ended by the next runner before its first tick.
- `queue.py`: the next card of the approved wave on main is opened, with its text made safe; the plan check of main reads a partial work tree (the README, the plan, the master document and the tasks' folders) and never the project's code.
- `tasks.py`: the task files, and which work has landed (the `Task:` lines on main).

**Cards: spec, build, review**

- `flow.py`: the state machine of a card, from intake to done, and what each state waits for.
- `runner.py`: the loop that reads every card, decides, runs at most one agent and records the result.
- `controlled.py`: which cards, roles and sides the owner's orders hold back at a tick, and in what order the cards come.
- `agents.py`: the launch of each role and what bounds it, the role tables, the fence round untrusted data, the places lessons and skills are read from on main, and `prompt`, the one way into `scripts/prompting/` (it applies the refusal to name the hidden checks folder); and the other model family at the end of the ladder.
- `accounts.py`: with two accounts, the gate that says why no agent starts until each key held is tried, with what an answer from GitHub means for the reviewing key (the tries themselves and the words are `scripts/protection/twoaccounts.py`) and the refusal to land a change the builder did not open.
- `adapters.py`: starts a model tool and finds out how it ended.
- `budget.py`: the least that agents may use at once, so a laptop is not taken over.
- `gates.py`: the checks the runner itself posts on a pull request head.
- `infrarules.py`: decides, from a saved infrastructure plan alone and the list in `scripts/infra/refused.json`, what needs a second, separate yes: a data store or DNS zone removed or replaced, a data store changed in place in an attribute that can lose data, and a widening of access.
- `gateprofile.py`: what a good acceptance test is for a language (the command of a profile, the code a TypeScript test may not load), and the test servers of a gate.
- `use.py`: a day's limit of use per model family, added up from the runner's own records on the cards.
- `servers.py`: servers by name: the recipes in the project's pack, started, checked, used and stopped by the kit.
- `evidence.py`: what a reviewer is shown: the change, the spec, the tests and the checks.
- `carry.py`: which earlier approvals still hold when main has moved.
- `selfreport.py`: the machine's own cards for a red main or a rolled-back release, and the mark that proves them (their words are `scripts/management/selfwords.py`).
- `circle.py`: the same failure on several cards: one mark of what failed where, the count and the hold on new builds.
- `lost.py`: what the project once had on this computer and no longer does (the owner's private words, the approval records), said on the page.
- `halts.py`: a halt and the one runner of a project live on GitHub; the halt files and the runner id are the local copy.
- `decisions.py`: the owner's choices on a card that waits for a person, from the records the page's button writes.
- `records.py`: the run records, written by the runner only and chained so a change shows.

**The guard (agents may not do certain things)**

- `hook.py`: every tool call an agent makes is judged here before it runs.
- `classifier.py`: the second judge for a call the fixed rules allow.
- `leaks.py`: the privacy and secret scan, of a change and of what would be published.
- `inboxrules.py`: what in the inbox decides: whose words an item is, which proposals may be shown to the owner or acted on, which presses one offers, which question may be answered, whether what an item was closed with is still true, and whether two open items disagree.
- `relay.py`, `relay_client.py`, `sandbox.py`: real mode, where an agent holds no token and runs in a container; the container's box is a clone (the files and all the history), and the disk is asked for both before it is made.

**Landing (the checks machine)**

- `mergejob.py`: the one module that lands: grades each change in a clean copy, checks the approvals, lands it, tests main.
- `surfacerules.py`: the old agent-instruction files, gated: no agent starts while main lists them and the owner has not chosen, and no change an agent makes to one lands.
- `freshcall.py`: Kilburn's own call on a folder that has a past, as one table over measured facts: a new project, a new home, or in place, with the reason for each hazard found and the duty that follows.
- `setupstops.py`: what set-up, install and `init` stop on before they ask or write: the repository named in three places, a project with a history, the folder that is not the project's, and whether a folder is the new home its plan's making made (its token and record, its one commit) and whether it is exactly the copy the plan describes.
- `settingschange.py`: what decides a settings change: the stamp an owner's approval is for, the item they decide on, and what a settings file is refused for.
- `codemap.py`: the one place the core asks the code reader (`scripts/codemap/`) for the map of main's head; none without it.
- `machine.py`: the loop around one pass of it, and the exit when the machine has nothing to do.
- `approvals.py`: the owner's records, one format, and the one reader of them.
- `answers.py`: the owner's typed answers kept under the owner's mark (that no command reaches a cloud, that a repeated name is not private) and the reading of one; the names command writes them.
- `hidden.py`: hidden checks the builder cannot see, copied to the machine without a text that is in the repository (the proof that the gate catches a planted fault is `scripts/hiddenproof/`).
- `fullrun.py`: the scheduled full run of main's tip (every gate, every landed acceptance command) when a grade runs only what a change reaches, its status and mark, and the page's words about it.
- `release.py`: staging after a landing, production on the owner's promote, rollback when safe.

**The owner's view**

- `page.py`: the page as computed: every card, what waits for the owner in the order that matters, and what is in progress; the drawing of it is `scripts/reporting/pagerender.py`.
- `marks.py`: a small state kept in one comment on the page issue (read by the cut-over, the heartbeat and the summary).
- `learn.py`: what the grade holds a lessons file to (the form, the cap, what a lesson may not carry) and the opening of a lessons change; the proposer of lessons from a miss seen twice is `scripts/lessons/`.
- `notes.py`: what a card learned about some files, kept as notes the merge job checks, the owner approves and a later prompt may carry.

**What set-up publishes**


## Beside the core: adopting an existing project

A package of its own, with a ceiling of its own and a narrow way in (the core imports `adopt` and `cutover` by name).

- `scripts/adoption/__init__.py`: marks the folder as the package.
- `scripts/adoption/adopt.py`: facts about a half-built project, and a factory that acts only on what it created.
- `scripts/adoption/cutover.py`: handing the landing of changes from the old process to the factory, one checked step at a time.
- `scripts/adoption/timers.py`: the workflows on main that run on a timer and that nothing shows harmless (no write granted, no secret or token named): what set-up puts on the administrator's list and what the cut-over waits on.
- `scripts/adoption/toolprofile.py`: which test tool a project's files show, and so which gate profile matches; read by set-up, adoption and doctor.

## Beside the core: the kit maintainers' own tools

A package of its own, with a ceiling of its own and one import line in `scripts/factory.py`: a project running a factory
never calls them.

- `scripts/kitkeeping/__init__.py`: marks the folder as the package.
- `scripts/kitkeeping/fragments.py`: change notes that only add, so two builders never collide on one file.
- `scripts/kitkeeping/flowtable.py`: the check that the flow document is not stale.
- `scripts/kitkeeping/publishcheck.py`: publishing a clean copy of the kit without its past, and checking what would go out.
- `scripts/kitkeeping/settingsrules.py`: a settings change read for the factory: main's settings at its merge base, its own, and main's now.

## Beside the core: the first hour

A package of its own, with a ceiling of its own and one import line in `scripts/factory.py`: the interview, the files a
project needs, and the skills. What the deciding code reads from this work (the ignore list, the branch protection the
merge job asks for, the map marker, the labels, the test command it finds, the lessons template, and who lands as main
says) lives in the core module that reads it.

- `scripts/onboarding/__init__.py`: marks the folder as the package.
- `scripts/onboarding/wizard.py`: `factory setup`, the guided questions that write the settings.
- `scripts/onboarding/steady.py`: a line of progress on stderr when a step takes long, then again at intervals, naming the step as it is now; `doctor`, `status` and `adopt` use it.
- `scripts/onboarding/setup.py`: `init`, `doctor` and `protect`: the files a project needs, and whether every role can act as its account.
- `scripts/onboarding/redwords.py`: what set-up says when the project's own tests do not pass in its proof of the gate: the cause, in plain words.
- `scripts/onboarding/hiddenwords.py`: one plain line about the folder of hidden checks, for doctor and the page (what is in it is read by `sfk/hidden.py`).
- `scripts/adoption/oldfiles.py`: doctor's one line saying the old instruction files the owner agreed to hide are hidden from agents (the refusal to start over one is `sfk/agents.py`).
- `scripts/onboarding/install.py`: puts the skills and a short map where each model tool reads them.
- `scripts/onboarding/choose.py`: `factory choose where this-computer`, the owner's command that records where real work runs its agents (the typed words, then a settings change for the owner to approve).
- `scripts/onboarding/publish.py`: what set-up publishes: the page issue and the settings pull request, with the steps only the owner can do.
- `scripts/onboarding/firstrun.py`: the words and small questions of a stranger's first set-up, beside set-up: that GitHub cannot be reached as it needs (the tool signed in, the repository there and writable), what a refused set-up still leaves, the AI tools it found by the names the pages use, the questions that ask for a repository and a test command, and what install says before it writes outside the project.

## Beside the core: the code map

A package of its own, with a ceiling of its own and one small module in the core that asks it (`codemap.py`): a computed
map of a project's code, a pure function of one commit. Standard library only. `scripts/codemap/INTERFACE.md` says how
the core calls it.

- `scripts/codemap/__init__.py`: marks the folder as the package and names what it offers.
- `scripts/codemap/areas.py`: the nearest unit with its own build, test or package identity, found by rules and no model.
- `scripts/codemap/assemble.py`: the map of one commit from the file list and what was read: areas, imports, the graph, the tests of each file.
- `scripts/codemap/builder.py`: the build: list the commit's files, read what is new to the cache, write the map.
- `scripts/codemap/cli.py`: `factory map`: build, show, check; the core's one module calls it and nothing else.
- `scripts/codemap/gitio.py`: everything the map reads comes from git's own objects, never from the working tree.
- `scripts/codemap/history.py`: which files change together, which change most and what is too big, anchored to the commit.
- `scripts/codemap/query.py`: reading a kept map: the project page, an area, one file, the files that match some task paths.
- `scripts/codemap/ownerwords.py`: the owner's paragraph about the code on the page and in set-up, from the reader's own numbers (whether the map is on is `sfk/codemap.py`).
- `scripts/codemap/render.py`: the words: what the map says, in plain language, from the map's own numbers.
- `scripts/codemap/resolve.py`: from a raw import to the project file it names, by the project's own layout.
- `scripts/codemap/resolve_scala.py`: Scala imports followed to files by package and declared name, Java and Scala of one build together.
- `scripts/codemap/store.py`: the cache: one record per file content, so a file that did not change is never read again.
- `scripts/codemap/testmap.py`: which tests exercise which files, by import and by name, each entry saying which.
- `scripts/codemap/tools.py`: an optional helper the project's machine already has (`ctags`); it never decides anything.

## Beside the core: asking a built code map

A package of its own, with a ceiling of its own: it reads a map that is already built and writes nothing. The code map
(`codemap`) builds, stores and renders; this package answers questions put to it.

- `scripts/mapquery/__init__.py`: marks the folder as the package.
- `scripts/mapquery/command.py`: the `map` command: its parser entry and what it does, which the command line asks for by naming this package.
- `scripts/mapquery/commands.py`: the command line of `map find` and `map classes`, added to the map's own.
- `scripts/mapquery/classes.py`: the class of each file a task names (generated, data, lock, vendored, code, doc) and the largest.
- `scripts/mapquery/find.py`: `map find`: where words are in a commit, in names, paths and text, ranked and bounded.
- `scripts/mapquery/reach.py`: who imports some files and which tests cover them, from a kept map.
- `scripts/mapquery/reading.py`: how the map is read for a task: the paths a task covers and the order in which an area's files are read, taken by the agents' slice and by the analysis so that there is one ranking.
- `scripts/mapquery/say.py`: the plain lines `find` and `classes` print, from the answer's own numbers.
- `scripts/mapquery/pages.py`: how many rows of a list are shown, and the one sentence that says "N of M" and how to see the rest.

## Beside the core: the language readers

A package of its own, with a ceiling of its own, which the code map imports and which imports nothing of the map. A
reader turns one file into names, imports and kind and holds no state of the repository; the map assembles, stores,
queries and renders what they read. What needs every path or every declared name at once (resolving an import, which
tests cover which files) stays in the map.

- `scripts/readers/__init__.py`: marks the folder as the package.
- `scripts/readers/jvmtests.py`: a test or a stub of a JVM language read into facts (names as a compiler reads them, imports, package, lines) and the code a task's paths hold: text in, facts out, no verdict (the verdicts are in `gateprofile.py`).
- `scripts/readers/buildfiles.py`: the libraries and plugins a JVM build file (sbt, Maven, Gradle, a version catalog) names.
- `scripts/readers/judging.py`: the shape of a spec's judging command: the project's own test command word by word, with only the class, the path and the module filled.
- `scripts/readers/buildtools.py`: what a project's own files hold of a JVM build tool: whether a build file is there (an sbt build under `project/` alone counts), the launcher that starts it (an executable named for the tool at the root or in a `bin/` or `build/` folder), the sub-project of an sbt build that holds the tests, the test command and install command a folder's files show (set-up's gates read them).
- `scripts/readers/workflows.py`: the workflows of a project that run by themselves: each timer with what it costs a month, and the ones that merge or push, the project's own merge process.
- `scripts/readers/docstates.py`: what a project's documents say about the state of a task or requirement, and where two documents disagree about one id.
- `scripts/readers/analyse.py`: what one file's content says, as a small record that depends on nothing else.
- `scripts/readers/langs.py`: what a file is from its name: its language, and whether it is code, a document or data.
- `scripts/readers/links.py`: which project path each symbolic link, and each path under a linked folder, stands for.
- `scripts/readers/notebook.py`: a Jupyter notebook read by its cells (code cells as code in the kernel's language, the rest as documents).
- `scripts/readers/pyread.py`: Python read by the standard library's own parser: public names, imports, pass-through files.
- `scripts/readers/pytestconf.py`: the file-name patterns a project's own pytest settings says are tests (`python_files`).
- `scripts/readers/rules.py`: reading other languages by a small table of rules, saying so and never claiming a parser's exactness.
- `scripts/readers/sbt.py`: an sbt build file read for the folders of its sub-projects.
- `scripts/readers/modules.py`: which build module depends on which, read from sbt, Maven and Gradle build files.
- `scripts/readers/scala.py`: Scala (and its worksheets and sbt files) read by rules: packages, definitions, imports, the names a file uses.
- `scripts/readers/stdlib.py`: the standard library's top-level names, in a leaf the map and the merge job both ask.
- `scripts/readers/testfiles.py`: whether one file's name is a test's and whether it imports a test framework.
- `scripts/readers/tsconfig.py`: a tsconfig or jsconfig read from text alone (comments, extends), and the path aliases it holds.

## Beside the core: the team's own packs

A package of its own, with a ceiling of its own: the reader of the packs a team keeps on main under `.factory/packs/`,
and what each part of a pack would have the kit read or run. The core's `pack.py` asks it, and holds the checks and
proofs of every part, because those decide whether a pack may land. Read from main only, bounded and scanned. Standard
library only.

- `scripts/teampack/__init__.py`: marks the folder as the package.
- `scripts/teampack/brief.py`: `factory plan brief`, what the planner reads before cutting tasks, in one bounded text.
- `scripts/teampack/packcmd.py`: the `pack` command: what is on main, a kit pack copied in, and the pack change opened for it.
- `scripts/teampack/closed.py`: the paths a team closed to tasks, each with its reason, read for the plan check; their form and size are checked in the core (`pack.py`).
- `scripts/teampack/glossary.py`: the team's own words, one line each, checked for form and size.
- `scripts/teampack/reader.py`: the one reader of pack files from main, with its bounds, the form of `pack.json` and the table that names each part's owner; what is wrong with a pack is said in the core (`pack.py`).
- `scripts/teampack/profilecheck.py`: a pack's profile files and the commands they would have the kit run, listed for the owner; what a profile may hold and whether its tool's recorded output reads as it says is checked in the core (`pack.py`).
- `scripts/teampack/testwords.py`: what the spec writer is told about where its tests go, how they run and (for a compiled language) the stub of a class its test names, from the profile of each gate.
- `scripts/teampack/rules.py`: the team's own skills and conventions for a prompt: which roles and paths each is for, the bounds on what is read, and a convention marked when the code it was taken from is gone; both parts are checked in the core (`pack.py`).
- `scripts/teampack/serverpart.py`: the servers part of a pack seen from the reader: the commands its recipes would have the kit run, listed for the owner; the core (`pack.py` with the server module) checks the recipes and proves a change by starting, waiting for and stopping what it adds.
- `scripts/teampack/profilesays.py`: the words for a gate whose profile cannot be told from the files (two test tools are present) and for an sbt gate that names no sub-project where several hold tests; set-up and doctor say them, and set-up does not turn such a gate on unproven.

## Beside the core: helping to write a plan

A package of its own, with a ceiling of its own and one import line in `scripts/factory.py`: what helps write a plan
does not decide whether it lands. The guard that does decide, that a functional specification's ids were made after its
last change, lives in the core (`functional.py`).

- `scripts/planning/__init__.py`: marks the folder as the package.
- `scripts/planning/trace_words.py`: what the plan's trace says in plain words, for the plan screen and the planner's brief (the check itself is `sfk/trace.py`).
- `scripts/planning/contradiction.py`: a requirement the trace says is new, set beside what the code map finds for the words the plan searched, as a note and never a refusal.
- `scripts/planning/goals.py`: the plan key `replaces` (what the plan check says about the links of a replacement to the task it replaces), the reasons that make a card a failed candidate of its goal, and the limit's boundary; pure, read by the queue's hold of a goal whose replans are used up.
- `scripts/planning/landing.py`: a pull request as a card reads it, and whether its merge reached the project's own main branch (the `main` setting): GitHub's own answer, the same for the runner, the page, the health reading, the roster and the plan card.
- `scripts/planning/wavefacts.py`: what a wave report reads besides the wave's own cards: the number its measure moves, the wave each card belongs to (by its `Wave task:` line) and what the agents' runs took.
- `scripts/planning/idpattern.py`: puts the plan's id pattern back as it was when a command that reads a project's settings returns.
- `scripts/planning/formatting.py`: the project's own formatter run over a file the factory writes, from the project's root: it helps write and decides nothing.
- `scripts/planning/problemwords.py`: one problem of the plan check in plain words for the owner (which problems there are is decided in the core).
- `scripts/planning/requirement_ids.py`: `factory plan ids`, a functional specification kept as given and the requirement ids made for its units.
- `scripts/planning/staleness.py`: what changed on main since a task's spec was written (the commits after it that touched the files the task may change, not the task's own, with their subjects, for the builder and the reviewer) ; computed from git on every call, never stored (which commit removed a path, where a task landed and its manifest are what the core decides the reopen on: `codemap.removed`, `codemap.landing`, `codemap.manifest`).

## Beside the core: what reports

A package of its own, with a ceiling of its own: what tells someone what happened and decides nothing about what may
land. The core calls it (the page, the machine's pass, the runner's tick and the command line); it calls the core's
readers; nothing in it writes a status, a label or the state of a card. What the deciding code reads from this work
(`leaks.clean`, which decides whether a lesson or a note may be kept) lives in the core; the urgent card the machine
opens for its own failures (`selfreport.py`) decide, so they stay in the core.

- `scripts/reporting/__init__.py`: marks the folder as the package.
- `scripts/reporting/agentwords.py`: how many agents the factory runs at once and why, for the owner (`sfk/budget.py` works the number out).
- `scripts/reporting/pressedwords.py`: what a refused press means to the owner, and what to do (`sfk/decisions.py` refuses it).
- `scripts/reporting/codewords.py`: the doctor's line about the code, with the same numbers as the page's paragraph (whether the map is on is `sfk/codemap.py`).
- `scripts/reporting/queuewords.py`: what stops the queue, in plain words for the page (`sfk/queue.py` finds it, `stops`).
- `scripts/reporting/pagenotes.py`: the page's notes about a model side that waits, test servers that never start and a full run that failed or is overdue, and a checks machine with too little disk (the holds, the statuses and the run are kept by `sfk/runner.py`, `sfk/gateprofile.py` and `sfk/fullrun.py`).
- `scripts/reporting/placement.py`: the sentences that say where a project's agents run, whether approvals are protected from them and where the checks run, for doctor, the page and the runner's start.
- `scripts/reporting/accessline.py`: the line `doctor` prints about how the model tools reach their models (sign-ins or relay keys) and what an agent could reach.
- `scripts/reporting/slotlines.py`: the lines `factory status` prints about the agents' slots: how many run of how many may, what runs and which cards wait and why.
- `scripts/reporting/settingswords.py`: a settings change in the owner's words: each key, old and new, the ones that turn a guard off or widen what runs first, a key it does not know shown raw and named.
- `scripts/reporting/gitfolder.py`: what doctor says of the shared git folder and the grade wrapper: replace refs, hooks, settings that run a program, a wrapper that mounts the project.
- `scripts/reporting/buildsays.py`: what set-up says of an sbt build it reads: a sub-project id that is not the shape of an sbt id is not proposed as a gate's module, and a build whose sub-projects it cannot see is said; it decides nothing.
- `scripts/reporting/summary.py`: the owner's one short message a day.
- `scripts/monitoring/ticking.py`: a line of progress every so often while one long step runs (the copy of the project to grade a change, the checks of it), so a command on a large project is never silent.
- `scripts/reporting/beside.py`: the pull requests people have open, compared with a task's paths: a note on the page and in a builder's prompt, never a hold; what a person wrote is data in an untrusted block.
- `scripts/reporting/health.py`: `status` and `health`, where every card is and whether finished work reached main.
- `scripts/reporting/heartbeat.py`: when the runner and the machine last ran, kept on GitHub.
- `scripts/reporting/haltside.py`: what beside the core reads or says for a halt and for one runner per project: the owner's sentences and this clone's runner id.
- `scripts/reporting/report_wave.py`: what a wave cost and did, computed each time and never written.
- `scripts/reporting/pagerender.py`: the page as drawn: the page body and the page file made from what `page.py` computed; it decides nothing, and no deciding module imports it.
- `scripts/reporting/pagesays.py`: the page's display sentences (progress, the protection and wrapper notes, what to read first, what adoption found, how long a card has waited): what `page.py` calls by name to say what it computed; it decides nothing.

## Beside the core: the maintainers' release commands

A package of its own, with a ceiling of its own and one import line in `scripts/factory.py`: what the kit's maintainers
run to make a release. A project running a factory never calls it, and it decides nothing about what lands.

- `scripts/maintainers/__init__.py`: marks the folder as the package.
- `scripts/maintainers/publishtext.py`: how `factory publish-check` reads a tracked file: a text file that is not plain UTF-8 is a finding, never a skip, and the placeholder for the public address is what it looks for.
- `scripts/maintainers/publishfigures.py`: what `factory publish-check` refuses of a private run's figures: a listed note (`private_figures.json`, which docs/PUBLISHING.md step 3 reads too) that still holds its figure, and a line that names a private project with a duration, a memory size or a count.
- `scripts/maintainers/demo.py`: `factory demo`, the walks of a new project, a half-built one and a mature one, in plain words.
- `scripts/maintainers/ceilings.py`: the size ceilings as they must read after a release, counted from a commit and written by one command, so no one types a number.

## Beside the core: what an agent is told

A package of its own, with a ceiling of its own and one way in, `agents.prompt`: the text an agent is told is advice to
a model, and the runner reads GitHub afterwards and never trusts what an agent prints. What decides stays in the core.

- `scripts/prompting/__init__.py`: marks the folder as the package.
- `scripts/prompting/mapslice.py`: the code map's slice of a task as the paragraph an agent is told (`agents.map_section` is the way in); the reach and design checks it is built beside stay in `sfk/codemap.py`.
- `scripts/prompting/layout.py`: the evidence a reviewer is given and the words round the data an agent is told not to trust (the retry data and the merge job's notes), laid out as text (`sfk/evidence.gather` reads the evidence and `agents.fenced` writes the data inside the fence, both in the core).
- `scripts/prompting/build.py`: the instructions each role finishes with, and the assembly of a prompt from the card, the evidence, the lessons, the skills, the code map and what earlier cards noted.

## Beside the core: the command line

A package of its own, with a ceiling of its own and one import line in `scripts/factory.py`: the definitions of every
command, its options and its help text. What each command does stays in `scripts/factory.py`; nothing here decides
anything.

- `scripts/commandline/__init__.py`: marks the folder as the package.
- `scripts/commandline/dispatch.py`: what each command does once the core has let it go on: arguments mapped to calls, and the lines printed; for a command a package carries, it asks each package named in `PACKAGES` in turn.
- `scripts/commandline/parser.py`: `build_parser`, the parser of `factory` with every command and option; `PACKAGES` names the packages that carry their own commands (each a `command.py` with `add` and `run`), and a named package that cannot be imported stops the kit.
- `scripts/commandline/refusals.py`: the words a command says when it cannot start: a folder with no settings.

## Beside the core: the managing layer

A package of its own, with a ceiling of its own: a record of every agent run, the roster rebuilt from GitHub, the owner's
controls (pause, resume, which card takes the next free place, the other side, the halt) as owner's records, and the
file one chat session hands to the next. It reads and words; what a control holds back, and the halt, are decided in the
core. Standard library only.

- `scripts/management/copyroom.py`: the size of a full copy of the project said before it is made, the one refusal when the disk does not hold it, what one agent's work area takes, and the lines about it for set-up and doctor Before set-up's first question it says what the proof of the gate needs when the disk is short, and the proof then not made is a gate not proven, which the owner may accept.
- `scripts/management/__init__.py`: marks the folder as the package.
- `scripts/management/roster.py`: the roster: who runs now, the last runs that finished, what waits and why, and the controls in force, read from GitHub (a local run record only names a run still going).
- `scripts/management/rosterwords.py`: the roster in plain words, one block per kind, with what to do about what waits.
- `scripts/management/waiting.py`: what `factory status` prints after its table: every item or card that waits for the owner, with the line to type, from the facts the page is drawn from.
- `scripts/management/readerstate.py`: whether the inbox's reader could run on the last pass, kept on this computer, and the page's sentence for messages that wait for a reader that could not run.
- `scripts/management/pagewords.py`: what the page says of an item waiting for the owner: what each choice on a parked card does, and what approving or holding a plan, notes or a pack lets in, and the title and sentence of the two halts and of a main that stayed red (which choices are allowed and which press counts are `sfk/flow` and `sfk/decisions`). It also holds the labels of the choices, the sentences of practice mode and of no machine account, and the note of records that could not be copied in.
- `scripts/management/choicewords.py`: what the owner is told when a card is parked and what they may choose, and the words of a refused choice (which choices are allowed is decided in the core).
- `scripts/management/claimwatch.py`: when this computer first saw the tip of the runner's claim, kept in a small file in the git folder, so a runner started afresh each pass learns how long the claim has been silent (what that silence means is decided in the core).
- `scripts/management/claimwords.py`: what the runner's claim on `refs/factory/runner` says (the commit's message, the sentence for a project another runner holds, and the line when GitHub does not take the claim); whether to take or move the claim is decided in the core.
- `scripts/management/export.py`: `factory records export --redacted`: the run records written out one line each with secrets withheld by the kit's own scan, private names replaced and the kit's version in each line's notes; it prints and changes nothing.
- `scripts/management/runs.py`: a named record of every agent run on its card (who, which tool, how many tokens and minutes, at what level) and its end line, written by the runner.
- `scripts/management/controls.py`: the owner's standing orders (pause, first, other, halt, pace, takeover) read from the approval store, and the words that say what each one did.
- `scripts/management/handover.py`: the hand-over of a conversation: the file on main (`docs/conversations/<name>.md`), its local half (`.factory/work/handover/`), and the first prompt of a new chat from it.
- `scripts/management/command.py`: `factory roster`, `pause`, `first`, `other`, `halt` and `resume`: parser entries and what each does.
- `scripts/management/codexcalls.py`: what the guard is asked for each call Codex sends to its hook: the forms of a patch, a command and a list of words, and the refusals that are only a reading of text; the check decides every path and command.
- `scripts/management/selfwords.py`: the title, body and done-when of the machine's own urgent cards (red main, failed staging, rollback); words only, `sfk/selfreport.py` keeps the key (one card per failure) and opens them.
- `scripts/management/boxrecord.py`: what the kit reads of the one folder a box can write, with care (a plain file, read up to a stated size; anything else is a stop) and in its own words; it reads and says, the runner acts; the reading of the folder and the stop line for what cannot be read are `plain_lines` and `BAD` in `sfk/hook.py`.
- `scripts/management/hookcanary.py`: the canary of a tool whose hook is wired into its own folder: a run that made tool calls and left no decision of the guard is one whose hook did not run; it reads and writes the run's records, the core acts on the park.

## Beside the core: the inbox

A package of its own, with a ceiling of its own: what the owner or an agent says to the factory, kept in the words it
was said in, sorted into a proposal by one read-only run, and confirmed by the owner on the page. Nothing in it is an
instruction before the owner's press; that hold, and what happens after the press, go through the core's own paths.
Standard library only.

- `scripts/inbox/__init__.py`: marks the folder as the package.
- `scripts/inbox/arrival.py`: what an item that changes the plan would hold of the cards being built, and the items that do not agree with each other or with the plan, shown side by side.
- `scripts/inbox/digest.py`: the owner's one sentence a day about what came into the inbox, counted from the store's rows.
- `scripts/inbox/close.py`: closes an item with something `sfk/inboxrules.py` finds true, and opens it again at a pass when that stopped being true.
- `scripts/inbox/answerwords.py`: the sentences the owner reads about a question a job asked and the answer to it.
- `scripts/inbox/command.py`: the command: keeps what was said, or answers a question the team asked.
- `scripts/inbox/confirm.py`: the inbox's items on the owner's page, and what the owner's press does: act on the proposal or drop the item.
- `scripts/inbox/pagelines.py`: what the page says of the inbox: the open items with their age, the ones nobody dealt with in time as roadblocks, and the release note's line.
- `scripts/inbox/propose.py`: the machine's pass: one read-only model run proposes what an item is and where it goes; the proposal is stored with its hash.
- `scripts/inbox/route.py`: where a confirmed item goes: a plan change the owner still approves, an answer, or the controls; it acts only on the owner's yes and looks at the proposal again. Its clone of the project holds only the plan's files (the queue's list of them), and is removed when it cannot be made.
- `scripts/inbox/routewords.py`: the sentences the owner reads about closing, routing, ages and items that disagree.
- `scripts/inbox/questions.py`: a job's own question: left in its run's folder, filed by the runner as the run's, waited for by its card, answered by the owner's recorded press and written as a note the card's next run reads.
- `scripts/inbox/source.py`: the inbox item a card came from (the item closed with the card as its pointer), named on the card's run records.
- `scripts/inbox/store.py`: an item kept as an issue with its words as said, who wrote it told from the account and never from the text.
- `scripts/inbox/words.py`: the sentences the owner reads about the inbox.

## Beside the core: asking a model tool for its levels

A package of its own, with a ceiling of its own: the probe that asks each model tool, on the owner's own sign-in, which
levels it offers, and the tool's own names for them as data. Which level a run takes is decided in the core, and a
level is used only after the tool has answered that it works. Standard library only.

- `scripts/modelchoice/__init__.py`: marks the folder as the package.
- `scripts/modelchoice/command.py`: the `model` command: each job's level in words, `probe` and `set JOB LEVEL`, which prepares the settings change and changes nothing.
- `scripts/modelchoice/words.py`: the page's words about models, put first in the line the runner already leaves for the page: which level each job runs at and how many of the levels in use the tools confirmed (nothing when no job names a level).
- `scripts/modelchoice/probe.py`: asks each model tool, with one tiny request per level on the owner's subscription and never a key, which levels it can run, keeps the four plain answers for the day, and reads them back (`levels_of`); which level a run takes is decided in the core. The tool's own short level names are data in `levels/`, used only after the tool answered that the level works.

## Beside the core: the analysis of the code

A package of its own, with a ceiling of its own: a description of the code written by a model, kept only where a
quoted line of the code bears it out, dated by the files it read and stale when they change, and a way to ask it a
question. It is advice to a reader; nothing that decides imports it, which a test holds. Standard library only.

- `scripts/analysis/__init__.py`: marks the folder as the package.
- `scripts/analysis/store.py`: the kept analysis, one record per area under `.factory/state/analysis/`, and what code says of it with no model: each paragraph's files by content id, fresh or stale, the count against the map's areas; never read by anything that decides.
- `scripts/analysis/words.py`: the label and the freshness words every printing of the analysis carries; a stale paragraph is given by its words alone, never its text.
- `scripts/analysis/writer.py`: the writer of one area's paragraphs: a bounded input read from a commit, the model's answer parsed, and only a paragraph with a quoted line the trace's own check accepts kept; the others are dropped and counted with their reason.
- `scripts/analysis/checker.py`: the checker of a paragraph: a second model, of the other family when the project has one, asked of each statement yes or no against the quoted lines and the listed files; one no, or any answer that is not a plain yes or no, drops the paragraph.
- `scripts/analysis/run.py`: the bound on cost: the day's model runs counted (the checker's with the writer's), the areas taken most-imported first and only those with no or a stale description, at most so many paragraphs rewritten after one landing, and what waits kept for the report.
- `scripts/analysis/orient.py`: what the analysis gives a planner and a builder: for the areas a task or a trace names, the descriptions that are fresh and checked, each with its label and freshness words; a stale one by name only; after the measured facts, never before.
- `scripts/analysis/ask.py`: `map ask`: a question in words turned by a model into a few search words, searched by the map's own `find`, one more round at most; hits from the analysis are leads shown after the hits from the code, each labelled; the model is given in.
- `scripts/analysis/report.py`: the report after set-up in plain words, from the stored numbers and the map's: what was read, how much a model described, who wrote and who checked, what the checker dropped, one kept paragraph beside one dropped (or a labelled made-up one), and what is left. Its `status` counts what the analysis holds against the map's areas, with no model.
- `scripts/analysis/command.py`: the analysis's entries in the command line: the `analysis` parser entry, `analysis status` (asked of the report), and `map ask`, which the command line asks of this package before `map`'s own entries (a model chooses the words, so it runs only through the runner's own launch).
- `scripts/analysis/model.py`: the one way the analysis runs a model: through the `launch` the runner gives every agent (the sandboxed one in real work), in an empty folder, the answer read from the run's log after the prompt it holds.
- `scripts/analysis/tick.py`: what the runner does for the analysis on a pass: one area written and checked, within the day's runs and the paragraphs this landing may rewrite; a failure is said, never the pass's.
- `scripts/analysis/setup.py`: the question set-up asks of an existing project: whether a model should describe its code; asked only where a model tool has a sign-in here, after saying what it would take, and Enter means no.

## Beside the core: infrastructure

A package of its own, with a ceiling of its own: the probe that runs one fixed program through the owner's wrapper
and reports what it mounts, who it runs as and what it allows, and the helpers of the infrastructure card. What is
refused on that report is decided in the core. Standard library only.

- `scripts/infra/__init__.py`: marks the folder as the package.
- `scripts/infra/probe.py`: the fixed program that is run through the owner's wrapper, the tables of what a container tool makes itself, the reading of its output and the words (the check that it was the probe that answered is in the core); the run and what counts as more than the work are `wrapper_probe` in `sfk/mergejob.py`.
- `scripts/infra/steps.py`: the steps of the checks machine's start-up that this machine still lacks, in plain words, for `doctor`.
- `scripts/infra/card.py`: what marks an infrastructure card, the names of variables an agent is never given, and the card's start line.
- `scripts/infra/rolewords.py`: the one command that stores a missing infrastructure secret, which `doctor` prints, so the owner types the value in their own terminal.
- `scripts/infra/words.py`: the sentences a person reads about the project's infrastructure.
- `scripts/infra/run.py`: plans each factory pull request that changes the infrastructure files, once per head, and posts the plan status and its words.
- `scripts/infra/page.py`: the page's item for a plan, pressed for that exact plan hash, and what the press records.
- `scripts/infra/apply.py`: keeps each plan the machine made under its hash and applies only the kept plan an owner approved (and, for a removal of data, approved a second time), as a step of the release before staging's own, once, to the one account the command names; the cost of what was applied is kept beside each plan and in the text of its status on GitHub, and a plan GitHub names as applied that has neither a cost file here (by its hash) nor a cost in its status makes the total unknown, not zero, as does a main or an account of the machine that cannot be read: with a spend limit set, the owner's second yes then stands in for the check.
- `scripts/infra/drift.py`: every few hours runs the project's drift command on main's version, and a difference in the account that no change of the factory made opens one urgent card for the run of drift; it applies nothing.
- `scripts/infra/lint.py`: reads the `.tf` files of the infrastructure folder and refuses what a plan must never run or fetch (provisioners that run commands, the `external` and `http` data sources, a provider or module not pinned to one exact version, a module path outside the repository, a state place the owner did not set), with the file, the line and the reason.
- `scripts/infra/reading.py`: what the plan reader takes out of a plan before anything is judged: the statements of a policy, the address ranges with the ports of their rule, the names that differ, the words of a command that name a program; facts only, which `sfk/infrarules.py` judges.
- `scripts/infra/plan.py`: reads a saved plan file (OpenTofu's `show -json`, never through a link) into what it makes, changes, removes and replaces, the saved cost, and one plain paragraph for the page; what it does not understand is named as unknown.
- `scripts/infra/refused.json`: the list the owner can read, which `sfk/infrarules.py` decides from: the data stores and zones, the widenings of access with the attribute that shows each, and the resource types the reader knows.

## Beside the core: the pace of work

A package of its own, with a ceiling of its own: the owner's pace command (faster, slower, a number, back to the
setting), written as the owner's record, and the sentences that say what was chosen and why. The number of agents the
computer may hold, and the one that binds, are decided in the core. Standard library only.

- `scripts/pace/__init__.py`: marks the folder as the package.
- `scripts/pace/act.py`: what the command does: works out the number to ask for, writes the owner's record, and says what comes of it and why not more.
- `scripts/pace/choice.py`: reads the owner's pace once a tick and keeps the last one when GitHub cannot be read; the number is only an ask, which the core's limits cap.
- `scripts/pace/command.py`: the command: its parser entries and the branch that reaches what it does.
- `scripts/pace/words.py`: what the page says of the pace: the ask, a pace that could not be read, and the way to run faster while cards wait.

## Beside the core: work that goes in circles

A package of its own, with a ceiling of its own: the sentences that say what went in circles, on which cards and what
lifts the hold, and the drill's report of what it found missing. What counts as the same failure, the hold on starts
and the park of a card are decided in the core. Standard library only.

- `scripts/circling/__init__.py`: marks the folder as the package.
- `scripts/circling/words.py`: what an owner reads when one failure circles: why new builds wait and the repair card's goal.
- `scripts/circling/command.py`: `factory drill`'s parser entry and what it does.
- `scripts/circling/drill.py`: `factory drill`: each piece of local state, where it is rebuilt from, and what the loss of what only this computer holds costs (the owner's records already acted on, the saved infrastructure plans and the total spent among them).

## Beside the core: guarding set-up

A package of its own, with a ceiling of its own: the lock that stops two set-ups or installs running in one folder,
the marker that shows a set-up was killed half way, the probe of the records folder before the first call to GitHub,
and the one sentence for a master document already in place (keep your file where it is; it prints the two marker lines to put inside it). What may land is decided in the core. Standard library
only.

- `scripts/setupguard/__init__.py`: marks the folder as the package.
- `scripts/setupguard/guard.py`: the lock, the marker of a killed run and its clean-up, the probe of the records folder, the
  words for what stays on GitHub, the branch set-up may replace, the three sentences of a server that did not start, and the one sentence for a master document in the way (the refusal is `master_collision` in `sfk/plan.py`).
- `scripts/protection/keys.py`: what the probes of the reviewing and landing keys have passed (a keyed hash of each key, kept
  on this computer), and the owner's choice of two accounts at set-up (the question and the settings it means).

## Beside the core: the shapes of secrets

A package of its own, with a ceiling of its own: the table of token and key shapes, each with the look-alikes it must
leave alone, and the reader of whole key blocks. What is withheld from a post and what is refused are decided in the
core. Standard library only.

- `scripts/secretshapes/strength.py`: how strong a find is (a value of a secret's shape, a secret beside its name, a credential file by its name only) and the sentence for whoever administers GitHub, strongest first, with a folder of many files named once.
- `scripts/secretshapes/__init__.py`: the table of token shapes, the reader of a whole private key block, a token written URL-encoded or inside base64, the tracked files that hold a secret and the words about an answers file; it only finds.

## Beside the core: protecting a branch that has rules already

A package of its own, with a ceiling of its own: what `protect` says and does around a branch that already has
protection, and the proposal of the owners file by pull request. What the factory's protection is, and which of the
owner's required checks it must keep, are decided in the core. Standard library only.

- `scripts/protection/__init__.py`: marks the folder as the package.
- `scripts/protection/proposed.py`: the branch `protect` proposes the owners file on, and why the merge loop does not run that pull request.
- `scripts/protection/steps.py`: the owners file on a branch of its own with a pull request, never on the default
  branch; the reading of existing protection, the refusal without `--replace-existing`, and the merged rules with it.
- `scripts/protection/shape.py`: GitHub's answer about protection turned into the shape a write takes, so that nothing
  the owner has is lost when it is set again.
- `scripts/protection/labelrisk.py`: the words for the risk labels a card carries: the history that does not account for a label, and the once-said note of an ignored removal; the reading is `carried` in `sfk/mergejob.py`, where any label ever added counts and only an owner's removal takes one off.
- `scripts/protection/twoaccounts.py`: with `accounts_pool: two`, the probes of the reviewing key (it may read, and may not make a
  branch, post a status or write on the page; what a probe made is undone) as raw outcomes, and the words of the refusals; what an outcome means and the gate are `sfk/accounts.py`.

## Beside the core: taking over an existing project

A package of its own, with a ceiling of its own: what looks at a project that already has its own way of working with
coding agents, lists what it finds, asks the owner, words the call and copies the code into a new home. The call
itself (a new home, or in place with the old way hidden) and every refusal are decided in the core. Standard library
only.

- `scripts/freshstart/ownsettings.py`: the one plain question set-up asks when the tool settings that stop it are the project's own tracked files
- `scripts/freshstart/__init__.py`: marks the folder as the package.
- `scripts/freshstart/deny.py`: the one list of commands an agent's guard refuses by default and the reading of an entry; it finds the entry a command matches and the guard refuses.
- `scripts/freshstart/reads.py`: the system folders a read may reach beyond the work area, the names of credential files beyond those the guard already holds, the folders of the owner's records, and which reads of the project's own checkout above the work area are closed (a hidden file reached by another path, the rest of the checkout, another work area); it lists, the guard decides.
- `scripts/freshstart/runsigns.py`: the scripts, make targets and package scripts a look finds to hold a deploy verb or a push or a merge, the reading of a command that runs one (the file an interpreter is given, past the options that take a value; what a runner that discovers files takes in; a file under `.factory/`), and the package scripts an agent runs by name (the checks' and the plan's); it finds, the guard refuses.
- `scripts/freshstart/runners.py`: which scripts of which packages a package runner (`npm`, `pnpm`, `yarn`, `bun`) or a monorepo's task runner (`turbo`, `nx`, `lerna`) runs: the workspace it names or the package it runs in, the `pre` and `post` hooks, the lifecycle scripts of an install; it reads, the guard refuses.
- `scripts/freshstart/taskfiles.py`: the task files of a project read for the look at its scripts: the task graph of `turbo.json`, `nx.json` and `project.json` (what a task needs first), the tasks of `mise.toml` and `deno.json`; it reads, the guard refuses.
- `scripts/freshstart/hookless.py`: the words said when a model tool with no wired pre-tool hook is not started on a project that can reach a cloud; the refusal is the core's.
- `scripts/freshstart/wrapped.py`: how a command is found inside the programs and shell words that only carry it (`sudo`, `env`, `timeout`, a shell's `-c`, a keyword or brace group, `$'...'` quoting); it unwraps, the guard judges.
- `scripts/freshstart/sources.py`: the words of a command that name a place it reads from (git's folder, a clone's source, what `rsync`, `cp` and `source` take, `readlink`); it lists them, the guard judges each as a read.
- `scripts/freshstart/oldids.py`: an old plan's own ids beside the kit's: the sentence for a pattern that matches the kit's own ids, and an id written as a link read as the id; it reads and words, the old-plan reader writes the `(was X)` mark.
- `scripts/freshstart/planmeaning.py`: the words and tables that stand for "something a person or a test can see" and the list of open sites for the as-is facts; it reads and words, the plan check (`sfk/plan.py`, `sfk/trace.py`) refuses.
- `scripts/freshstart/namecheck.py`: the words of a plan that look like names (any script with capitals, every link and e-mail address), for the owner to look over before anything is posted, and the refusal of a text with a character that does not show; it lists, the core refuses.
- `scripts/freshstart/gitlink.py`: the work area's link to the repository as the kit made it (its `.git` file and the two files in its folder of the shared git folder), kept in the guard's environment, and how the link differs from it now; it reads and words, the core refuses any git command of an agent when the link was changed.
- `scripts/freshstart/greps.py`: how the greps read their words as GNU `getopt` does (a long option spelled by a unique start of it, an option that takes a value, `-d recurse` anywhere): whether a command searches a tree, whether it follows links, and which of its words are its paths; it reads, the guard decides.
- `scripts/freshstart/gitshared.py`: what an agent's git commands may write into the git folder its work area shares with the owner's checkout (its branch, tags, refs, stash, settings, notes, packs and hooks): one principle, a table of the subcommands and the judging of one command's words; it lists and judges, the core halts or refuses with the sentence it returns.
- `scripts/freshstart/hiding.py`: the old instruction files the owner agreed to hide, left out of an agent's work tree by file (a sparse checkout), and the git commands that would bring them back, the pathspecs that leave them out of a history read, the removal of a done card's work areas, and doctor's try of a read of a hidden file by its path in the owner's checkout; it lists and makes the tree (and leaves the same files out of the box's clone in real mode), the core decides to refuse a start.
- `scripts/freshstart/sparse.py`: which files an agent's work area holds on a very large project: the plan checker's is the plan's files alone (removed when its run ends), the others' the task's own paths, the files at the root and in the folders above them, the plan, and for a review the files the change touches; the whole project when the owner (`agent_area`) or the task (`full_area`) says so. It answers with the lines of the sparse list (no hidden file is ever named), writes the line a part area carries and tells the hook what to say of a tracked path that is not in it; `hiding.make` writes them and asks the disk first, and `management/copyroom.py` measures an area and counts each kind of agent's area in `status`.

  What it covers, while any file is hidden: `git sparse-checkout`, `read-tree`, `update-index`, `checkout-index`,
  `worktree add`, a setting of `core.sparseCheckout`, `checkout` and `restore` of a hidden file or a folder that holds
  one, `--ignore-skip-worktree-bits`; every way git reads the project's history (`show`, `cat-file`, `archive`, `blame`,
  `format-patch`, `bundle`, `clone`, `range-diff`, `difftool`, `unpack-file`, `fast-export`, `diff-index`, `diff-files`,
  `rev-parse <rev>:<path>`, `log`, `reflog`, `stash show` and `diff-tree` with `-p`, `-S`, `-G`, `diff` and `grep` given
  a revision, a range or `--cached`), while an agent that builds one task keeps `git status`, `git diff` of its own tree
  and `git log --oneline`. `diff`, `log`, `show`, `diff-tree` and `grep` run, as typed, when their pathspecs leave every
  hidden file out (`-- . ':(exclude)PATH'`: git itself names the files the pathspecs take in) or, for `diff`, `log`
  and `show` with options the guard knows, when the commits they read touch none (git is asked for the names only);
  the refusal then prints the command to run instead, with one `:(exclude)` for each hidden file or for the shallowest
  folder of which every tracked file is hidden (a project with thousands of hidden files names a few folders). A
  `rev:path` word stays refused whatever the pathspecs say. When a card is done its work areas are removed
  (`hiding.tidy`, called by the runner as the card closes); a read of the files that name what is hidden; a git command whose subcommand the shell builds
  (`git ${X:-show}`); a git command given a word built by a substitution (`commit` is let through) and a variable among
  the words of `checkout`, `restore`, `diff`, `log`, `show` and their kin; the command inside every `$(...)`, backticks,
  `<(...)` or `>(...)`, judged as one typed alone (a commit message built by a substitution runs only when its inner
  command passes; an unquoted heredoc message is plain text); and a line that runs git while it defines a function or an
  alias, sets the words with `set --`, or expands an array or `$@`. A list the guard was told of that cannot be read is
  treated as hidden files it cannot name: all of those commands are refused, with a sentence that says so. Known
  over-blocks: a variable or substitution among the words of such a command (`git checkout -b $BRANCH`), and a script
  written into a line that holds a function and runs git. The stated limits: a revision named so that no word of it
  looks like one; a program that runs git itself (an interpreter, a build tool, a hook of the project's own); a program
  that opens the object folder; the history the box carries, which holds every file; and a person at the same computer.
- `scripts/freshstart/timing.py`: how long a tool call may be and how long the guard may take before it refuses by itself (a command, path or pattern over the module's limits; a timer, an alarm signal or a watchdog thread; the limit the settings give the hook, longer than the guard's own); it measures, the guard refuses.
- `scripts/freshstart/namesyes.py`: the owner's names command: shows the repeated names once more, asks for the yes at a terminal and writes it under the owner's mark (`answers.py` in the core).
- `scripts/freshstart/uninstall.py`: what the kit made in the project, the home folders and on GitHub, with the exact undo of each, read from the tables set-up and install write from; it lists, and removes one verified item when asked.
- `scripts/freshstart/words.py`: the words of install about the skills folders it writes (a same-named skill of yours, a newer kit's set), the sentences of observe mode (one row each, driven by a test) and the old chats and scheduled tasks the cut-over names to stop; words only.
- `scripts/freshstart/repo.py`: the repository set-up, install and `init` act on, read from the folder's own address, and the words of the stops before a question or a write (two repositories named, a project with history).
- `scripts/freshstart/reposbelow.py`: whether repositories stand a few levels below a folder, bounded in depth, in entries and in time (a folder that holds them is no project).
- `scripts/freshstart/deploysigns.py`: the files of a project that can put it live (workflows, build files, scripts, named deploy files), one digest of what was read, and the owner's typed answer that nothing goes live, written under their mark.
- `scripts/freshstart/scripthop.py`: one step from a workflow or a package file to the scripts it runs by name, wherever they sit, so a check that runs a script is seen to read what the script reads.
- `scripts/freshstart/signkinds.py`: in what order the deploy scan reads (workflows, build and deploy files, code, then documents, logs and data), how strong each sign is, and the words for the strongest and for a build started outside GitHub.
- `scripts/freshstart/signscan.py`: the scan for what can put a project live: every tracked file of the origin's default branch, and each place it could not read, said as "not read" and never as "no"; the origin is fetched only where a person waits for a careful answer.
- `scripts/freshstart/oldkeys.py`: the names of the settings that older versions of the kit wrote and this one no longer has, which `common.older_keys` judges by.
- `scripts/freshstart/unknown.py`: the settings keys an older version wrote and this version lacks: read around for `fresh`, left out of the new settings with the old file kept beside, and the sentence that says so.
- `scripts/freshstart/surfacenames.py`: the usual names of the old agent-instruction files and the sentences of the gate on them.
- `scripts/freshstart/existing.py`: what set-up asks about a project that already has a past: its checks, its old queue, its agents and its ids.
- `scripts/freshstart/older.py`: an older install's settings file, named and shown beside the questions and never taken as answers.
- `scripts/freshstart/codexhook.py`: Codex's pre-tool hook as the kit writes it into the run's own tool folder, and the translation of what Codex sends and honours; it translates, the guard decides.
- `scripts/freshstart/grade.py`: the grade of an old instruction file by rules (every old file is hidden from the factory's agents; single lines that look like plain style rules are offered to the owner, and a line is carried over only on the owner's typed yes), and the rules the owner keeps, written as a convention of the project's pack.
- `scripts/freshstart/surfaces.py`: the old instruction files, tool folders and hook folders of a project, found, listed in plain words, with the single style rules offered to the owner, and what the owner is asked about them.
- `scripts/freshstart/timed.py`: of the jobs on a timer, which write to the repository and which only run, and the timer rules that live in infrastructure code.
- `scripts/freshstart/newhome.py`: a new folder made from the files of one commit under a temporary name beside the target and renamed into place only when git's own tree of the new commit matches the old one's file by file, with the old way's files left out and listed first, and the marker that takes back an unfinished make.
- `scripts/freshstart/leaving.py`: which files a copy leaves out for a secret, read from git's own tree without unpacking anything: a value of a secret's shape (the kit's own patterns), a secret's name beside a literal value (never a type, a placeholder, a variable or a sample), or a credential file's own name at any size; the files it could not look into, counted; and the kept files that import a left-out one.
- `scripts/freshstart/recordsplace.py`: where a new home's yes is kept when the old project's settings on main name no records folder: a place the owner names for the run (`--records`), checked (a `.factory-records` folder, outside every git repository, the old project and the new home), held in memory only, with the owner's own key made for it.
- `scripts/freshstart/madeby.py`: what the kit wrote down in the clone's own git folder of what it did: the digest of each file it wrote, the lines it added to the clone's own `info/exclude` and its outward acts; `fresh uninstall` removes a file only when its bytes are exactly what is written there.
- `scripts/freshstart/steps.py`: the steps of carrying out a call for a new home, with a state record in the new home so a re-run redoes nothing that is done: it makes the folder, runs the project's own quick check and reports what is red, and writes the note in the old folder only with the owner's yes; the other steps are named places the caller fills.
- `scripts/freshstart/command.py`: `factory fresh`: `--look` (the first question, what was found and what would be done, writing nothing) and `--state NEW_HOME`, the take-over's state record said in plain words (each step done or waiting, what was left out, an unfinished marker); the same file carries the owner's names command, the yes to the repeated names a plan shows.
- `scripts/freshstart/look.py`: every fact of Kilburn's call on a folder with a past, each read from the reader that knows it, with what it was read from; a reader that could not read gives none, never a quiet no.
- `scripts/freshstart/looking.py`: the words and questions of `factory fresh --look`: the first question, what was found, the call, each reason and duty, and the next command.
- `scripts/freshstart/callwords.py`: one plain sentence for every answer, reason and duty the call can return, and the label of each fact; a test binds them to the table.
- `scripts/freshstart/carry.py`: carrying out what the owner said yes to: a new home's steps in order with a state record, each shown as done or waiting, and staying in place (the duties and, when nothing of the old way runs, the enforcing settings, in one settings pull request).
- `scripts/freshstart/duties.py`: the duties of staying in place as one file for the settings pull request, and the status page's line about the ones still open.
- `scripts/freshstart/account.py`: the table doctor prints of which account runs what (each role's tool, its GitHub account, the account its tool is signed in as when the sign-in file names it, and where that sign-in is kept); it reads and words, and sends nothing.
- `scripts/freshstart/githooks.py`: the project's own git hooks (not samples, able to run) listed in plain words and offered as checks; it lists, the owner's yes decides.
- `scripts/freshstart/outside.py`: the places set-up and the owner's approvals write beside the project, outside it (the list for whoever administers GitHub, the folders of approvals and of what was applied), said before the owner's yes; it lists and writes nothing.
- `scripts/freshstart/hookprobe.py`: doctor's probe of the guard every agent call goes through: one forbidden call is piped to the command an agent is given, in a scratch folder, and the guard must refuse it; it asks and words, the guard decides.
- `scripts/projectasks/projectqs.py`: set-up's questions about the project's own checks and the repository's shape (the commands and the check names that stay green, a person's own repository, an empty one's first commit, who set the checks up, the services and the database the tests need, Docker, and the allowance for a stuck test run), asked with the sentences `projectasks` gives; it reads and words.
- `scripts/freshstart/chatside.py`: where set-up says the chat side's words (the opening, the account that lands work asked first, what an answers file may not give, the deploy question, the private names, what the chat states of itself); the sentences are `chatstart`'s, nothing here decides.
- `scripts/freshstart/outward.py`: the three named places of the fresh start's steps (the owner's yes, the repository, the push) put in order; what refuses is `sfk/setupstops.py`.
- `scripts/freshstart/homeconfig.py`: the list of settings a new home's own git settings file may hold before anything is pushed from it; it reads, the core refuses.
- `scripts/freshstart/standing.py`: the owner's standing answers that have no row on the status page, read from the approvals store; it lists, nothing here decides.

## Beside the core: the first day through a chat

A package of its own, with a ceiling of its own: the check of the computer before set-up, the record of which chat
tool is driving, the owner's answers and private names, an old plan carried over as evidence, and the hand-over for
the next day. What may land is decided in the core. Standard library only.

- `scripts/chatstart/__init__.py`: marks the folder as the package.
- `scripts/chatstart/arrangement.py`: whether the tools set for a project can do a day's work: the seven jobs, which tool would run each, the ways out that would make every job run (each found by asking the core again), and their words for set-up, doctor, the page and `other`; it decides nothing.
- `scripts/chatstart/arrangementwords.py`: the words of `arrangement.py`: what stops a day's work and each way out, a line for the way, a line for each thing the owner decides, what the way gives up, and a last line for an engineer.
- `scripts/chatstart/answers.py`: the owner's answers on the way to set-up: the yes parser, the place and the template of the answers file, and the words that keep an owner from being steered into practice mode.
- `scripts/chatstart/command.py`: `factory precheck`'s and `factory practice`'s parser entry and what it does.
- `scripts/chatstart/endings.py`: the words and small readers for how set-up ends and what it says of an older install: no connection, the cut of a before/after line round its difference, the state of the working copy before a pull, an install step told from a test, the two records folders, and the empty guards as one item; it words and decides nothing.
- `scripts/chatstart/commands.py`: the parser entries and the work of the commands `oldplan` (look at, keep, and read as evidence an old plan) and `comeback` (the hand-over and tomorrow's first words).
- `scripts/chatstart/credwords.py`: what doctor says of each role's token, each cause in its own sentence (not set, not accepted, another account, too few permissions, an organisation's approval, single sign-on), what an agent on this computer could read by kind of tool, and the approvals folder that is gone; nothing here decides what lands.
- `scripts/chatstart/family.py`: which tool the chat is, as the chat states it (kept as the chat says it, never measured), the steps for that tool, and the sentence of who writes and who judges, true for the tool that drives.
- `scripts/chatstart/localterms.py`: what `publish-check` looks for beyond the files: the owner's private names, the names of this computer less the words the owner settled with a `drop:` line (both read from the working repository given by `--terms-from`, never from the snapshot), and the sentence for each file found; it counts every finding and decides nothing.
- `scripts/chatstart/releasewords.py`: the build's own ids and phrases that a release takes out of the change log, and the old words it takes out of the learnings page; `publish-check` refuses a snapshot that still holds one, and decides nothing else.
- `scripts/chatstart/kitid.py`: doctor's line that says which kit this is: its version, its commit and a checksum of the core files, for a reader who compares it with the value recorded for the release; it reads and words, and proves nothing against someone who made the copy to deceive.
- `scripts/chatstart/handoff.py`: tomorrow's chat: the exact first words, the hand-over file of one fixed name they lead to, the approval path in plain words, and the time and cost of a wave.
- `scripts/chatstart/setuplines.py`: the sentences `doctor` says of the tools and jobs a project runs (a tool with no guard, Docker on a Mac, the secret scanner, one line for each job, the pre-tool hook's stops, the runtime of a side).
- `scripts/chatstart/decided.py`: what set-up's summary says the kit decided without asking: one sentence for each thing it found or took as its own answer.
- `scripts/chatstart/names.py`: the owner's private names, asked at set-up and kept in the untracked list the privacy scan reads, and the words and links of a plan that look like names, shown before anything is posted.
- `scripts/chatstart/namefold.py`: how the private names are looked for: one fold for the list and for the text, and one rule for where a name counts as found.
- `scripts/chatstart/filesafe.py`: writing one file of the project's own without following a link and without leaving it cut short: a link, a link on the way or a second name is refused, and the new bytes are written beside the file and renamed over it (refused too: a file that changed since it was read, a read-only file; the temporary file never stays). Every file the kit writes into the owner's project goes through it (`put` and `check` take a path as a caller holds it); the kit's own `.factory` state and the run folders do not, and `.git/info/exclude` is git's own file.
- `scripts/chatstart/namegroups.py`: the words and links of a plan that look like names, put in groups (the project's own repository links by host and path exactly, well-known public sites by exact host, file names git tracks, every other link and the words that look like people or companies said whole) so that the owner is asked about a few things; it sorts and words, the core refuses.
- `scripts/chatstart/oldshape.py`: the shapes of a real project's own plan as `oldplan take` reads them: a table whose rows carry ids is read as rows, prose round it, an HTML anchor and a heading are no requirements, a line too long to be one requirement is quoted at its first sentence with a pointer to its line, and the one report of what was not taken whole (five lines and a count, the whole list in a file).
- `scripts/chatstart/problemgroups.py`: what `plan check` says when it finds many problems: grouped by kind, with a count, the first three and one sentence of what to do for each kind; it words what the check found and decides nothing.
- `scripts/chatstart/planconvert.py`: an old plan and task list made into Kilburn's plan safely: the candidates listed for the owner, a read-only copy, the refusals that store nothing, and the old task list read as evidence with a quoted line checked in the named file.
- `scripts/chatstart/practice.py`: `factory practice`: for each step of the practice guide, whether the records and GitHub show it (with the evidence), and the record the owner pastes back.
- `scripts/chatstart/lookscan.py`: set-up's look for secrets in the files a project tracks: a pre-test of literals on bytes in place of every pattern on every file, a line of progress, a bound in time and in file size, and a count of what it did not read
- `scripts/chatstart/precheck.py`: the check of the computer before set-up (git, `gh` and its sign-in, each model tool, the network, the disk), each problem with its own sentence, and what is written in the folder the chat started in and above it (instruction files, hook commands, saved allow rules).
- `scripts/chatstart/skillclash.py`: a user's own skill that has a kit skill's name, or does a job a kit skill does; the install calls it.
- `scripts/chatstart/setupsays.py`: what set-up says and asks of the chat side beyond the answers file's own words: the opening, the private names, what the chat states of itself, the hazard line and the stop at a computer check that found a problem; it asks and words, and lands nothing.
- `scripts/chatstart/warning.py`: the sentences that say what Kilburn has not shown, said before "practice or real" and printed in practice mode.

## Beside the core: reports of what the factory did

A package of its own, with a ceiling of its own: the monitor's table and the replay of a review. They read what the
factory recorded and report it; nothing here decides what may start or land. Standard library only.

- `scripts/monitoring/__init__.py`: marks the folder as the package.
- `scripts/monitoring/monitor.py`: what agents and outsiders write is read for a request to leak or to take over; it flags and blocks nothing.
- `scripts/monitoring/review.py`: `review-run`, a whole run read again from its record through the current hook, classifier and monitor, and across calls for work split into halves; it writes nothing.

## Beside the core: reading dependency specifications

A package of its own, with a ceiling of its own: the reader of a project's dependency specifications. It returns what
it found; what is refused is decided in the core. Standard library only.

- `scripts/depspecs/__init__.py`: marks the folder as the package.
- `scripts/depspecs/pyproject.py`: the dependency specs of a `pyproject.toml` read with no TOML library, or the line it cannot read (what the package limit does with that is `sfk/limits.py`).

## Beside the core: the brief

A package of its own, with a ceiling of its own: the task's brief as every role reads it, its signature, the note a
risk label carries and the reader of the runner's round lines. What voids an approval and what is refused is decided in
the core. Standard library only.

- `scripts/brief/__init__.py`: marks the folder as the package.
- `scripts/brief/text.py`: the card's sections with a code fence respected (a heading inside a fence starts none, an unclosed fence is reported) and the normal form a signature is taken of.
- `scripts/brief/signature.py`: the signature of a brief, the id of a task from its marker, which keys of a card's signature differ from the build's (an older signature skips only what version 2 added, a risk is compared as additions only) and the words for each.
- `scripts/brief/body.py`: the closing mark of a card's body that says it is the queue's own and unedited, and what the queue does with an open card's body when its task changes (follow it, add the new sections to one from before, or leave a person's edit).
- `scripts/brief/rounds.py`: the ledger's round line with the rejected head (one per rejected head), the distinct heads read from it and the builds a card has had.
- `scripts/brief/cards.py`: the cards of a plan's tasks found by the task's id, so a task moved to another wave file keeps its card.
- `scripts/brief/labels.py`: the risk labels to add to an open card, the ones the plan dropped (add-only: they stay until an owner takes them off) and the one note about each.
- `scripts/brief/guard.py`: the brief of the card now as a signature, the runner's record of the brief the reviewers were shown (`Factory brief: <signature> (<role>)`) and the newest one read back; the core compares the two.

## Beside the core: what the guard judges of an agent's code

A package of its own, with a ceiling of its own: what the guard judges of code an agent writes and runs, each kind
refused only when the project's settings name it. Whether a command runs is decided in the core. Standard library
only.

- `scripts/agentguard/__init__.py`: marks the folder as the package.
- `scripts/agentguard/codeok.py`: the kinds of code the guard refuses in practice mode (an inline program, a script the task wrote, a tool option that loads a file the task wrote, a container run, a script from outside the work area), whether one is turned on in `agent_code_guard`, the commands the owner declared (never refused as code) and the sentence of a refusal with its way out.
- `scripts/agentguard/tooloptions.py`: the options of test and build tools that load a file or a module (a settings file, a plugin, a program file of awk or sed), the sentence for one the task wrote or from outside the work area, and the words that launch another command (`uv run`, `pipenv run`, `poetry run`, `conda run`) read as the command they run.

## Beside the core: a review's blocker lines

A package of its own, with a ceiling of its own: a review's blocker lines read as data, their words for the card and
the page line for suggestions. What a review does to the work is decided in the core. Standard library only.

- `scripts/reviewing/__init__.py`: marks the folder as the package.
- `scripts/reviewing/blockers.py`: reads the `Blocker:` lines of a review (never in a quote or a fenced block, twenty lines at most) and judges each against what the card serves, what the pull request changes and what its checks said; returns `blocker`, `inherited` or `advisory`.
- `scripts/reviewing/ledger.py`: the one small reader of the two lines the runner writes for this (`Factory hold: <head> <task>#<k>` and `Factory advisory: accepted <head>`); it counts nothing, and the count of rejected heads is not here.
- `scripts/reviewing/goalcontract.py`: reads the goal contract section of `docs/plan/requirement.md` (outside fenced blocks), says what is missing and holds the one test of a placeholder value (`is_placeholder`); whether a plan is refused for it is decided in `sfk/plan.py`.
- `scripts/reviewing/defectcard.py`: the linked defect card of an inherited defect: the key of its cause, its title and text (the reviewer's words quoted as data), how it is found again, how many are open and whether it landed or was dropped; it opens nothing and decides nothing.
- `scripts/reviewing/followup.py`: the words for a review that names no blocker, the follow-up card's title and body (one heading for each head, ten at most) and the page line for suggestions.

## Beside the core: opening a plan change

A package of its own, with a ceiling of its own: the kept card of a plan change, the three-way lookup of its pull
request, the re-attach check and the restore of the owner's files. Whether a card is closed or reused is decided in the
core. Standard library only.

- `scripts/planchange/__init__.py`: marks the folder as the package.
- `scripts/planchange/openchange.py`: the card, the branch and the pull request of a plan change, and what is done when GitHub's answer is lost between them: a card with no record of a pull request is kept and taken on by the next run.

## Beside the core: the computer the kit runs on

A package of its own, with a ceiling of its own: what differs on the computer the kit runs on (locks, process trees,
safe opens, the shell, text and paths) and the one seam that says which computer it is. Whether an agent may start is
decided in the core. Standard library only.

- `scripts/hostos/__init__.py`: marks the folder as the package.
- `scripts/hostos/host.py`: the one place that asks which computer the kit runs on (`is_windows`); nothing else tests the platform.
- `scripts/hostos/locks.py`: the one exclusive lock on an open file (`fcntl` on a POSIX computer, `msvcrt` on Windows); nothing else imports either.
- `scripts/hostos/procs.py`: the process trees of the kit's children: a process group on a POSIX computer, a Job Object on Windows (ended with the runner), and the one test of whether a process is there (`os.kill(pid, 0)` ends a process on Windows).
- `scripts/hostos/shell.py`: the shell that runs a project's commands (`/bin/sh`; on Windows the `sh.exe` beside Git for Windows) and a command line quoted for it.
- `scripts/hostos/textio.py`: the kit's text files as UTF-8 with `\n` line ends on every computer (a write that cannot be turned into `\r\n`).
- `scripts/hostos/safeopen.py`: a file opened as one file of its own, never a link in its place and never waiting on a pipe (`O_NOFOLLOW` and `dir_fd` on a POSIX computer; a look before and after on Windows).
- `scripts/hostos/account.py`: the account's user and group numbers (the zero number where Windows has none), whether a file is the account's own, and its home folder by the password database.
- `scripts/hostos/refusal.py`: the one sentence said on a Windows host by every command that would start an agent, and `agents_refused()`, which the core asks first.

## Beside the core: the search of names in pieces

A package of its own, with a ceiling of its own: the search of names on a large main, in pieces below git's limits.
Which names are held and what is refused is decided in the core. Standard library only.

- `scripts/namesearch/__init__.py`: marks the folder as the package.
- `scripts/namesearch/search.py`: which files of main count (one rule for main read whole and searched by git), a pass of git over a chunk of them for a group of names, cut in two until git can finish it, and the prefilter that rules out names whose capitalised words main does not hold.

## Beside the core: what decides a line of a plan

A package of its own, with a ceiling of its own: the kind of decider an acceptance line names, the one placeholder
test, a table's rows as requirements and the lookup of a name in the code map. What a check refuses is decided in the
core. Standard library only.

- `scripts/plandecide/__init__.py`: marks the folder as the package.
- `scripts/plandecide/decider.py`: what decides an acceptance line (a test, a command in backticks, `check: <name>`): the one rule a spec's `## Acceptance` lines are refused by and a plan's lines are noted (or, when the owner says so, refused when new) by.
- `scripts/plandecide/rows.py`: a table of a functional specification as one requirement for each row, and a table made one requirement before, kept as it was with a count of its edits, until a replan names its rows.
- `scripts/plandecide/namelookup.py`: whether a name a spec or a trace cites is a name in the file: the code map's record first, a Python definition next, the words of the file only where the map has no answer (and it says so).

## Beside the core: the published version

A package of its own, with a ceiling of its own: the published version written into every place of the kit's own
files that holds it. Whether a release may be made is decided in the core. Standard library only.

- `scripts/releasing/__init__.py`: marks the folder as the package.
- `scripts/releasing/setversion.py`: sets the version a release publishes in the code, `pyproject.toml`, `uv.lock` and every page that states it, refusing a version that is lower than the current one; with `--ceiling` it sets README's sentence about the core's ceiling to the one CONTRIBUTING.md states.

## Beside the core: the kit's own rerun of the tests

A package of its own, with a ceiling of its own: the kit's own rerun of the acceptance tests, the runner's report read
from a file the kit chose and the isolated command for each runner. Whether a change may land is decided in the core.
Standard library only.

- `scripts/goalcheck/__init__.py`: marks the folder as the package.
- `scripts/goalcheck/runs.py`: runs a wave's goal journey, or its deliberately wrong control, in a clean checkout of the delivered version through the release's own runner and returns the facts: whether it ran, its exit and the observation lines it printed.
- `scripts/goalcheck/records.py`: the record of a goal check, one file for each wave and delivered version, written without following a link and read only for the version asked for.
- `scripts/goalcheck/delivered.py`: the delivered version of a wave: main at the commit where the last of its tasks landed, read from git alone.
- `scripts/goalcheck/goalread.py`: what a wave's file asks of the goal check and the state the report and the page show, from the record of the current delivered version only.
- `scripts/goalcheck/passes.py`: the machine's pass for the goal check: runs the journey and its control once on a delivered version, asks the core for the verdict and records it.
- `scripts/rerun/__init__.py`: marks the folder as the package.
- `scripts/rerun/report.py`: reads the report file of a test run (junit XML, or the kit's own JSON with the mark that the run reached its end) into what each case did; a missing, linked, oversized, malformed or caseless file reads as nothing, and printed text is never read.
- `scripts/rerun/commands.py`: the isolated command for the kit's own run of the tests in a fresh copy, per runner: the working folder kept, the project's settings and plug-ins left out, the safe `pythonpath` of main's settings carried, a report asked for at a path the kit chose.
- `scripts/rerun/unittest_report.py`: the kit's own unittest runner for that second run; it writes its report once, at the end, so a run that ended early leaves none.
- `scripts/rerun/decide.py`: makes the fresh copy of the graded tree from git's objects (the files the runner loads by itself taken from main), runs the isolated command through the grade's own runner and returns the facts: what the change did to those files, the exit and each case's state; the core decides whether they refuse a change.
- `scripts/rerun/doctor.py`: tries each runner's isolated command on a stub project of each layout, so a command that fails an honest project is found at set-up.

## Beside the core: the builder's read-back

A package of its own, with a ceiling of its own: the builder's read-back before a build, its assumptions and the
callers it found read as data and checked against main and the code map, and the words of what is missing. What
holds a build and what is asked of the owner is decided in the core. Standard library only.

- `scripts/readback/__init__.py`: marks the folder as the package.
- `scripts/readback/reading.py`: reads the `ASSUMES:`, `CALLER:` and `UNRELATED:` lines a run printed (forty of each kind at most), checks each named caller against main (the file is there, the line is inside it, the file holds the name by `plandecide.namelookup`: the map answers first, the file's words where the map has none) and lists the files the code map says import the task's files that the read-back named neither way. It decides nothing.
- `scripts/readback/words.py`: the runner's read-back comment (`Factory readback: started|ok|redo|held`, the builder's words quoted as cleaned data), the second asking's words, the owner's question for a blocking assumption, the block the build prompt and the reviewers are shown, and the reader of the runner's own lines (only those count: the builder's account never writes its own pass).

## Beside the core: the independent goal check

A package of its own, with a ceiling of its own: the independent goal check on the delivered version, the project's
journey and its control run in a clean checkout, their observation lines read, and the words of what was seen. Whether
the goal is verified, failed or awaiting evidence is decided in the core. Standard library only.


## Beside the core: words about evidence

A package of its own, with a ceiling of its own: the text a reviewer is given about what a change reaches, and the
list of what to try again. Words from facts the core holds; what counts as evidence is decided in the core. Standard
library only.

- `scripts/evidencewords/__init__.py`: marks the folder as the package.
- `scripts/evidencewords/reach.py`: what the reviewer of a build is shown of the code's reach, laid out as text from the reader's own answers (the plan check's reach rule stays in `sfk/codemap.py`).
- `scripts/evidencewords/retry.py`: what GitHub shows went wrong on a failed head, as plain records for a writer's retry (which conclusions count as a failure stays in `sfk/evidence.py`).

## Beside the core: what set-up asks about the project

A package of its own, with a ceiling of its own: what set-up asks about the project itself: its own checks, the shape
of its repository and whether its tests notice a fault. It reads, asks and words; what is required and what is refused
is decided in the core. Standard library only.

- `scripts/projectasks/__init__.py`: marks the folder as the package.
- `scripts/projectasks/guardkeys.py`: which settings can lower a guard (the pattern and the list of those that cannot) and when a change lowers one; it classifies, the settings change's words say it.
- `scripts/projectasks/personal.py`: a repository that is not the usual shape, read and said for set-up: a person's own account, an empty repository, the logins GitHub vouches for; it reads and asks, the protection decides.
- `scripts/projectasks/testsfound.py`: the test tools a workspace's members name, the package manager a lock file shows, and the Python tests found that no gate runs
- `scripts/projectasks/projectchecks.py`: the check commands a project's scripts and CI files name and the check names its main branch's protection already requires, for set-up to offer; it finds, protect requires.
- `scripts/projectasks/proofnotice.py`: the parts of the proof that the tests notice a fault that read and say: the sample of files, the count, the sentence for a thin suite, the clean copy, the unsaved-work warning and the time question; the proof decides.

## Beside the core: proposing lessons

A package of its own, with a ceiling of its own: what the factory proposes to teach its agents, from what reviewers and
checks refused. It reads, groups and words a proposal; what a grade refuses about lessons, and the owner's approval, are
decided in the core. Standard library only.

- `scripts/lessons/__init__.py`: marks the folder as the package.
- `scripts/lessons/propose.py`: `factory learn`: refusals read from the comments the runner and the merge account posted, grouped by their reason, and one proposed line for a reason seen on two different cards (the form, the cap and the grade are `sfk/learn.py`).

## Beside the core: the proof of the hidden checks

A package of its own, with a ceiling of its own: the proof that the hidden checks catch a planted fault. It plants, runs
the core's own grade on a scratch copy and reports; which checks are hidden and what is refused is decided in the core.
Standard library only.

- `scripts/hiddenproof/__init__.py`: marks the folder as the package.
- `scripts/hiddenproof/proof.py`: one known fault planted on a scratch copy of main, the core's own grade run on it, the result kept per wave and the page's notes about a wave whose checks did not catch it (`sfk/hidden.py` holds what a check is).
