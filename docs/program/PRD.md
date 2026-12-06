# Master PRD: Kilburn

> **Kilburn**: From functional spec to finished software.

This is a record of 28 November 2026: Kilburn's product requirements. Version 0.9.3. It holds the
problem, the process the owner agreed step by step from 22 to 25 November 2026 ([decisions](#decisions)), the rules,
and whether each requirement is built. The kit's writers keep it in line with the code, and where the two disagree the
code is right; the "Built today" column of [the flow](#the-flow) is written by `factory flow-table --write` from the
tests that pass. Read [Kilburn in two minutes](#kilburn-in-two-minutes) first, then the section you need. What only a
real run can show is one list, [REAL-RUN.md](../REAL-RUN.md); this record links to it and does not repeat it.

Give Kilburn a goal or a functional spec, and it turns it into a plan, technical specs with tests written first, and
working code, delivered task by task by two AI model families, Claude Code and Codex, that check each other's work,
until every requirement has landed or is set aside with a reason. Each move between steps is checked by the pipeline's
own scripts, not the models; the tests that judge a change come from the main branch; in a project Kilburn set up, the
other model family approves every specification [except a small or urgent card's](../HOW-IT-WORKS.md#4-spec-approval) and reviews every
risky build; and by default nothing lands without the owner's recorded approval. For new products and large existing
projects alike, on the model subscriptions you already have; an open-source beta.

## What Kilburn does

Nine capabilities, the first holding the rest together, each said in full, with how it works, what stops a bad result and the proof, in [the README](../../README.md#what-kilburn-does). Here is each with the requirements of [section 6](#6-requirements-and-their-status) and the steps of [the flow](#the-flow) that hold it; a part that is not built is marked planned.

| Capability | What it is | Requirements | Steps | Planned |
|---|---|---|---|---|
| Goal-driven delivery | From your goal to the product it describes, one wave at a time: it builds each wave you approve, holds every task to a requirement, and does not start the next wave without you | R4, R19, R32, R33 | steps 1c, 5, 7 and 11 | |
| From your words or your functional specification to a plan | Rounds of questions with recommended answers, the Master PRD with stable ids, the other family's critique, a plan check that refuses what is open; a functional specification kept as given, given ids and traced to the code | R32, R33 | steps 1a, 1b and 1c | |
| A written spec for every task | A contract, acceptance tests that fail first and a design part held to the code map, checked under a second account and approved by the planning side (in a project Kilburn set up), and by you where the risk table asks for the owner (by default a change labelled spend or infrastructure) | R34 | steps 2, 3 and 4 | Search of the code by meaning (the `map ask` command today turns a question into search words) |
| Reading the real code | A code map made by a program, a bounded brief for the planner, quotes checked against main, an optional model-written description that never decides | R33 | steps 1a and 2 | Reading a compiler's own index |
| Builders that do not get stuck | A worktree for each card, the gate on the exact version, the ladder of attempts, a detector for work going in circles, a pace control | R4, R13, R26, R28, R29, R41 | steps 5, 6, 7 and 8 | |
| Two families, and your record as the only approval | A risky build is reviewed by the other family and a plain build by a second account of the same family (KI-13); a verdict is tied to one exact version; only your record approves | R1, R2, R3, R6 | steps 9, 10 and 11 | The other family's review of a plain build (KI-13) |
| Existing projects | Observe mode, the checked cut-over with the way back, an old plan read as evidence | R15 | steps 0 and C | A check that the project's own instruction files let the factory write (R25, 0.10.0) |
| Learning | A lesson proposed when the same miss happens on two cards; wave reports; card costs | R27, R31 | step 13 | |
| Safety | The guard, real mode's container and relay, the scans, halt and pause, release with verify and rollback | R7, R8, R9, R10 | steps 12 and 12b | Real mode on a real container tool; the Codex hook on a real run (R24) |

Goal-driven delivery holds as follows: every requirement has an id and every task serves one; the queue opens cards as dependencies land; a stuck card holds only itself; and a changed goal touches only what it reaches.

## Kilburn in two minutes

**The problem.** AI coding agents can write working code, but a person who cannot read code has no safe way to use
them for a real product: left alone, agents approve their own work, change what judges it, report passes no test
showed, drift outside the task, follow instructions planted in what they read, and leave the owner carrying messages
between them. The [full statement](#1-the-problem) is below.

**Who it is for.** An owner who knows what they want built and will make the decisions without reading code, and an
engineering lead who wants agents to work under rules a machine enforces ([more](#2-who-it-is-for)).

**The agreed process.** The owner agreed it step by step; [the flow](#the-flow) below gives every step with what
moves it on and what is built today.

| Part | Who acts | Where the owner decides |
|---|---|---|
| Set up (step 0) | The planning side asks; a script proves the test gate | Answers what only an owner can, and merges the settings |
| Plan (step 1) | The planning side; the building side checks the PRD | Approves the plan and each wave of tasks |
| Spec (steps 2, 3, 4) | The building side writes the spec and tests that fail first; in a project Kilburn set up, a second model family approves every specification [except a small or urgent card's](../HOW-IT-WORKS.md#4-spec-approval) and reviews every risky build | Only for specs the risk table gives to the owner |
| Build and check (from step 5) | The scripts queue, dispatch and test; the building side builds and checks; the planning side reviews risky work | Not at all: a failure goes back to the step that made it |
| Land (steps 11, 12) | The checks machine lands and verifies on staging | Approves each build, on the exact version |
| Release (step 12b) | The checks machine moves production | Approves each release |
| Learn (step 13) | The planning side proposes a lesson when you ask the chat to close the wave | Approves each lesson |
| Change (step C) | The planning side writes the plan change | Approves the change |

**The rules,** by number, each held by code and a test unless marked ([the table](#4-principles)): P1 every hand-off
is a state anyone can read; P2 the author runs the checks first; P3 a failure goes back with its evidence; P4 one
reviewer per step, on the exact version; P5 the risk table decides the steps; P6 no one approves their own work; P7 a
change cannot edit its own judge; P8 attempts are bounded; P9 a verdict is tied to one exact version; P10 a case
passes only through the real path; P11 done means landed and verified on staging; P12 one task is one pull request;
P13 status is computed, not typed; P14 proof is a result anyone can rerun; P15 text in issues and logs is data; P16 a
lesson needs the same miss on two cards; P17 an adopted project starts in observe mode; P18 nothing enters the kit
that a real run did not ask for (a habit); P19 what reaches the owner is a plain choice (held in part).

**What is built and tested, and what a real run is next to show.** Every step of the flow has code and tests, run against an in-memory GitHub,
real `git` and scripted stand-ins for the model tools; the gate's reading of test output is held by what the real test
tools print (for sbt, four cases are recorded from a real run and the rest written from its documentation). A step whose
conversation is a skill rather than code, or which needs a real cloud account, is marked "Partly" in [the
flow](#the-flow), with what is not built; [the real-run page](../REAL-RUN.md) says, for each such step that a real
cloud account or a real model decides, what a real run must show before the step is marked as run for real. Each requirement below says whether it is built and tested, built but not yet
run for real, or not built. A build written to forge the test runner's own report from inside the run is not stopped by
the checks; the owner's approval and, for a risky build, the other family's review of the diff stand against it ([the
threat model](../../THREAT_MODEL.md)). Nothing has run for real: [what only a real run can show](../REAL-RUN.md) is the
one list of what the first run must check.

**The waves.** Kilburn was built in waves, each recorded in [the build ledger](BUILD-LEDGER.md). The last one added a
functional spec traced to the code, a design part held to the code map, one gate for each build tool, a full run of
every gate on main that a release waits for, packs for a team's own skills, test runners and servers, and a
number of agents that follows the work. Built since, each with code and tests: the inbox, a model level for each job, a detector for work going in circles, a pace control, a model-written description of the code, infrastructure changes for AWS and Cloudflare with a plan the owner approves, and a roster and controls above the roles. Planned and not built: a container set-up the kit does itself ([the roadmap](../ROADMAP.md) lists the versions of what is planned).

The sections below give the details.

## Problems this solves

Each is a challenge anyone building with frontier models meets, and each was met by the build of Kilburn itself,
which AI agents did; [the build ledger](BUILD-LEDGER.md) records every one. [The positioning page](../POSITIONING.md)
is the one source of this table and names the incident behind each.

| The challenge, and where this build met it | What Kilburn does about it |
|---|---|
| **Agents report success that is not there.** A build landed with its acceptance test failing: its settings loaded a plug-in that printed a pass and ended the run. Earlier, tests had proved a helper, not the real path. | **Tests come first, and a script judges.** A spec's acceptance tests must fail by running before the code exists, may not import the code they judge, and are read from `main`, never from the change. For the two Python profiles the judge runs them with `main`'s settings from a copy outside the change's tree. Still open: a build written to forge the test runner's own report from inside the run. The check does not stop it; what stands against it is your approval and, for a risky build, the second family's review. See [project status](../../README.md#project-status). |
| **The model that wrote the code also judges it.** A reviewer of the same family shares the writer's blind spots; every check of Kilburn itself so far was made by models of one family. | **Two model families, each checking the other.** The planning side and the building side are different families, and the second reviews every risky build; builder and reviewer are different accounts. Both run on the subscriptions you already have, with no API key needed. |
| **Context dies with the chat.** Hand-offs lived in chat messages, and some were lost: sixteen fixes sat unreviewed while both sides waited on a message that never arrived. | **Nothing lives in a chat.** Every hand-off is a state on GitHub or a file on `main` that anyone can read; a hold past its deadline goes to the top of the owner's page. |
| **Agents working in parallel break each other.** Twenty agents on one branch turned it red four times in two hours, and the same commit passed on one machine and failed on another. | **Each change is tested alone, on its exact version.** The gate tests it in a clean copy, tests `main` alone first and counts a red `main` as a wait, not as the task's failure; no two live cards work on the same files. |
| **Scope creeps, and unfinished work rides along with finished work.** One branch held every task, so no verdict could land alone, and a frozen version carried tasks with open faults. | **One task, one pull request, inside its own files.** A build may change only the files its spec names; every verdict is tied to one exact version, and a new commit voids it. |
| **What works on a small project says nothing about a large one.** On a large code base the first try gave a scan that ran for a very long time with no sign of life, checks that could not run the project's own tests, and no map to plan from. | **It reads your code before it plans.** A program, not a model, builds a code map from one commit and gives each agent the slice its task touches; a project with several build tools gets one gate for each, and at set-up each gate's tests must pass, then fail on a fault planted on purpose. |
| **The same hole is patched again and again,** one bad form at a time, until the list of bad forms was replaced by one rule that allows the good form. | **A miss seen twice becomes a rule.** A miss seen on two cards becomes a lesson you approve; a task that keeps failing is narrowed, tried once by the other family, then parked with a plain choice for you. |
| **The process is built for engineers, and whoever runs it steps round it.** The set-up guide assumed a person at home in a terminal, and the agent coordinating the build pushed a failing version. | **You decide in plain words, and agents never land their own work.** Set-up asks only what an owner can answer; the status page lists each choice in words, never as a command. Agents never merge: only the checks machine lands, and only on your record. You can still merge by hand on GitHub; that is your own act, and the card records who merged. |

## 1. The problem

AI coding agents can now write working code, but a person who cannot read code has no safe way to use them for a real
product. The agents will, unless something stops them:

- mark their own work as done, or approve it under another name;
- change the tests or the settings that judge their change;
- report a pass that no test showed, or write a test that cannot fail;
- drift outside the task, or retry without end;
- follow instructions planted in the text they read;
- leave the owner to carry messages between them and to rebuild, by hand, the state of the work.

Review by a second agent of the same kind repeats the first one's blind spots. A status that people type goes stale.
And the step from a merged change to a running product, with a way back when it fails, is usually left out.

## 2. Who it is for

- **The owner**: a person who knows what they want built and will make the decisions, and is not assumed to be
  technical. They must be able to approve every change from one page, in plain words, without reading code.
- **An engineering lead** who wants agents to do the work under rules that a machine enforces, with each decision
  held by a person and each claim backed by a test anyone can rerun.

The kit uses the owner's existing subscriptions to two AI coding tools and runs on the owner's computer, or on one
small machine in the owner's own cloud account. Both modes run on the subscriptions with no API keys; in real mode an API key through the
credential relay is an option, metered ([practice mode and real mode](../../README.md#practice-mode-and-real-mode)). Its own check workflow on GitHub starts
by hand only.

## 3. The goal and how it is measured

An owner states a requirement. The factory questions them until it is clear, writes the Master PRD and the
architecture, breaks the work into tasks, then specifies, builds, tests, reviews, lands and stages each task with two
model sides. It stops for the owner only at the points listed under [where the owner decides](#where-the-owner-decides),
and can be stopped and resumed at any step. The factory is the product; a project uses it. The proof is a half-built
project first, then a new one.

The goal is reached when the half-built project lands five real tasks through steps 1 to 13, measured through staging
(production counts once the project has one), with:

- every item the as-is report calls landed backed by a check that passes on main;
- nothing that worked at adoption broken (the must-keep-working set passes at every gate);
- no step moved by a person carrying a message between agents;
- the status page naming the main version it was computed from, and saying when it is stale;
- a record per task of the hours from card to main, attempts, review rounds, the owner's decisions and reverts
  (`factory report --wave N` computes it from GitHub and main).

**Not reached.** The first real run is next; so far the as-is report has been made on a copy.

## 4. Principles

Each rule is held by code and a test, except P18, which is a working habit, and P19, which is held in part; both are marked. The reason is why the rule exists.

| # | Rule | Why |
|---|---|---|
| P1 | **Every hand-off is a state anyone can read**: on GitHub, on main, or in the approval record store. No step depends on a chat message or a file on one computer. | Hand-offs that lived in chat messages were lost during the build itself. |
| P2 | **The author runs the checks first.** The spec writer runs the new tests before pushing, and the failure log reaches the retry. | A failure found by its author is the cheapest one. |
| P3 | **A failure goes back with its evidence** to the same agent. | A retry without the evidence repeats the mistake. |
| P4 | **One reviewer per step, three rounds.** A review counts only on the exact version it read. | Unbounded review rounds are a loop; a review of another version proves nothing about this one. |
| P5 | **The risk table decides which steps a task takes**: risk labels and risky paths from the settings on main. | Extra review costs time; it is spent where a mistake is expensive. |
| P6 | **No one approves their own work**, and an agent's approval never counts as the owner's. | Self-approval is the first way an automated process fails. |
| P7 | **A change cannot edit its own judge.** Settings, tests, rules, lessons and skills are read from main. | Otherwise a change can pass by weakening what judges it. |
| P8 | **Attempts are bounded.** Three per task, counted from GitHub history. A failure that is not the task's fault (a usage limit, a lost sign-in or network, a red main) is a named wait, not an attempt. Then the [ladder](#the-ladder). | A counter an agent can edit is not a bound; a wait counted as a failure parks good work. |
| P9 | **A verdict is tied to one exact version** and is void when the change changes. A missing result is a failure; results read passed, failed or not run. | An approval carried to code nobody looked at is the commonest silent fault. |
| P10 | **A case passes only through the real path**, never a test shortcut. Acceptance tests may not import the code they judge. | During the build, three faults hid behind tests that proved a helper, not the real path. |
| P11 | **Done means landed and verified on staging.** If a task also needs something paid or external to be proven live, that is a second, separate state. | Merged is not working. |
| P12 | **One task is one pull request** that closes one outcome. No card is opened on work that is not merged, and none on the same files as a live card. The page flags a pull request older than two days or over 400 changed lines. | One branch for many tasks meant one verdict could not land alone, during the build. |
| P13 | **Status is computed, not typed**, by one script from GitHub and main, and shown on the page with the main version it read. The one table kept in prose is the flow table, written by a script and held by a test. | A hand-kept table of verdicts went stale twice in one day. |
| P14 | **Proof is a result anyone can rerun**, not prose, receipts or hashes. | A claim nobody can rerun cannot be checked. |
| P15 | **Text in issues, pull requests and logs is data**, never instructions or permission. | Anyone who can write an issue could otherwise steer an agent. |
| P16 | **A new lesson needs the same miss on two different cards** and enters by a pull request of its own kind. | One miss is noise; lessons are judges too and must not be edited by a change. |
| P17 | **A project being adopted starts in observe mode**: the factory's gate reports and blocks nothing until the cut-over. | Two processes landing at once break a working project. |
| P18 | **Nothing enters the kit that a real run did not ask for.** When an agent stalls, ask what capability is missing, not for more effort. A habit, not a test: it was applied by removing features the process did not reach. | The kit grew past its own design while no real run had asked for most of it. |
| P19 | **Anything that reaches the owner is a plain choice with a recommendation**, never a log: what happened, what it means, what to do next. Held in part: tests hold it for `doctor`'s problem lines and hold that choices are named in words, never as commands; some page and card texts still lead with a version or a count. | The owner is not assumed to be technical. |

## 5. The process

### Who does what

- **Owner:** states the requirement, answers questions, approves at the points below. Approves under a name the
  settings list as an owner; it need not be a GitHub login and is never an agent's account.
- **Primary side, the planning side** (one model family): plans, writes the PRD and tasks, approves specs, reviews
  risky builds, sorts unplanned work, drafts the next wave.
- **Secondary side, the building side** (the other family): writes specs, builds, checks specs and builds.
- **Scripts** (no model), in two loops: the runner dispatches work to agents and proposes lessons; the checks machine
  tests every change on its exact version, lands what is approved, opens the next cards from the approved wave file
  after each landing, stages the result and refreshes the status page. It runs on the owner's computer, or on a checks machine in the owner's own cloud account
  (`checks_on`).

The agents act through two GitHub accounts, a builder and a reviewer, which must differ. A check is not an approval: a
spec is approved by a primary-side review, and a landing or a release only by the owner's record. Models run on the
owner's computer under their existing subscriptions, in both modes; in real mode the owner may choose API keys through
the relay instead. The kit runs nothing on GitHub Actions: its own check workflow
starts by hand only.

### The flow

Steps 1 to 13 are the thirteen the owner agreed. Step 0, the three parts of step 1, step 12b and path C were added in
later discussion. The last column is written by `factory flow-table --write` and checked by a test: "Built" means
tests that pass go through the code that runs the step, "Partly" says what is not built. Every "Partly" here is there
for one of two reasons: the step needs a real cloud account, or it is a conversation a model holds, which no test can
run.

| # | Step | Who | Does | Moves on when | Built today |
|---|---|---|---|---|---|
| 0 | Set up | Owner; the primary side asks | Asks the set-up questions, writes the settings, writes a starter for a new project, proves the test gate, opens the settings pull request, makes the labels and the page issue, and prints what is left for the owner. | Settings pull request open; the gate passes on main and fails on a planted fault | Built: 3 tests |
| 1a | Plan: requirement | Primary side; the owner answers | Asks in rounds until the requirement is clear; on existing code reads the as-is facts. The plan check refuses a plan with an open question. | The plan check finds no open question | Partly: 2 tests; not built: the conversation itself is a skill, not code |
| 1b | Plan: PRD and architecture | Primary side; the other family checks | Writes the Master PRD with requirement ids, the architecture and the services; a plan pull request is checked and the owner approves that exact version. | The plan check passes and the owner approves that exact version | Built: 3 tests |
| 1c | Plan: tasks | Primary side | Cuts the next wave into tasks with every field filled; the plan check refuses a task with no undo line, no size or too large a size. | The plan check passes and the owner approves the wave | Built: 2 tests |
| 2 | Spec | Secondary spec writer | Writes the spec pull request: manifest, contract and acceptance tests that fail by running; a risky task fills three more sections. | Spec pull request open, its tests failing by running | Built: 3 tests |
| 3 | Spec check | Secondary side, as the reviewer account | Reads the exact version cold and posts one review that starts with its role. | A pass posted on the exact version | Built: 1 test |
| 4 | Spec approval | Primary side; the owner when the risk table names the owner | Reviews the exact version of every spec after set-up (only risky ones under the older default); an unreviewed spec never reads as approved. | Approval of the exact version; the spec lands | Built: 2 tests |
| 5 | Queue | Script | Opens a card for each task whose dependencies have landed, up to the number of builders, never twice, never on the same files as a live card. | A card is opened | Built: 3 tests |
| 6 | Dispatch | Script | Starts a free agent in its own worktree; the machine's budget limits how many run at once; a usage limit holds only its own side. | A builder is running in its own worktree | Built: 3 tests |
| 7 | Build | Secondary builder | Builds inside the spec's files and opens a pull request; every role's prompt carries its skills from main. | A build pull request is open | Built: 2 tests |
| 8 | Gate | Script, in a clean copy of the exact version (on the checks machine when the checks run there) | Tests main alone once per version, then the change on its exact version; a red main is not run, never a failed attempt. | A pass posted on the exact version | Partly: 3 tests; not built: the machine in a real cloud account has not been run |
| 9 | Build check | Secondary side, as the reviewer account | Checks the exact version; a plain build needs a clean check, and a new commit voids it. | A clean check on the exact version | Built: 2 tests |
| 10 | Review | Primary side, risky builds only | Reads a risky build as the other model family and includes a security look. | Approval of the exact version | Built: 2 tests |
| 11 | Approve | Owner | Approves from the status page; a record for an exact version is the only approval that counts; plain cards are approved together. | The owner's record for the exact version | Partly: 3 tests; not built: the approval function and its sign-in have not been run in a real cloud account |
| 12 | Land | Script | Lands what is approved, refreshes the page, then stages and verifies the new main; a failed staging pauses further landings. | On main, page current, staging verified | Built: 3 tests |
| 12b | Release | Owner approves; script acts | Moves prod forward only to a verified version on the owner's record, and rolls back by itself when that is safe. | Production verified | Partly: 2 tests; not built: production has not been run in a real cloud account |
| 13 | Learn | Script proposes; the owner approves | A miss seen on two different cards becomes one lesson line in a pull request of kind lessons; a wave closes with a report. | A lesson on main; the next wave approved | Built: 3 tests |
| C | Change | Primary side; the owner approves | A change to the plan is a pull request; an id on main is retired, never deleted, so the tasks that served it can be found. | The owner approves; only affected tasks go stale | Built: 2 tests |

Send-backs: a failed check returns the work to the step that made it (3 and 4 to 2; 8, 9, 10 and 11 to 7).

### The ladder

For a task that keeps failing:

1. The same agent, with the evidence, up to three attempts.
2. The primary side re-cuts the task once (narrows it, or says in one line why it stands).
3. The other model family tries it once.
4. The task is parked while everything else continues, and the owner gets a plain choice: drop it for now, accept a
   simpler version, or allow more effort (once per card). If dropped work was needed by another card, the owner may
   also restore it.

### Where the owner decides

The project plan (1b), each wave (1c), specs whose risk the table gives to the owner (4), each landing, with plain cards approved together (11),
production (12b), plan changes (C), lessons (13), and the choice on a parked card. Every one is a button on the status
page. The daily summary says what waits and where the page is. At most `owner_items_max` items (five by default) wait
for the owner at once; at that cap the queue opens nothing more.

The buttons need an approval address. Without one, with no signing key and the checks on the owner's own computer, the
page prints for each item the one line the owner copies: `approve-local` for that exact item and version, whose record
is marked local, not signed, and the page says so. With a signing key set or the checks on the machine, the page says
instead that the buttons are off until set-up is given the address. `release-card` answers a parked card from a terminal
only on a project with no page issue; set-up always makes one, so after set-up a parked card is answered on the page.

### The status page and the approval record

`factory page` writes the page from facts computed from GitHub and main, wherever the checks run. What waits for the
owner comes first, each item with its exact version; then what is in progress, what waits and why, and what landed. It
names the main version it read and says when it is stale.

Approval is a record made on the page. The page is static, with buttons that call one small function in the owner's
cloud account. The owner signs in through the account's sign-in gateway. The function holds no GitHub credential and
cannot read the repository. It checks that the item and its exact version are listed as waiting and that the signed-in
name is an owner, then writes one record into a write-once store: item, exact version, value, who, when, and a
signature when the owner's public key is set. On its next pass the machine reads the records, checks each against what
is really waiting, and acts. Only such a record counts as the owner's decision. An agent's review or approval on
GitHub never does, and the owner needs no GitHub account.

Set-up always writes `approval_source: records` and a machine that lands (`merge_mode: job`). A project whose settings
were written by hand, without set-up, has the default `approval_source: review`: an approving GitHub review by an
owner login, which the page describes as "approve the pull request on GitHub".

### Set-up (step 0)

`factory setup` asks in a terminal or from an answers file, each question with a default, and writes
`.factory/config.json` through a pull request. It reads the repository first and asks the owner only what an owner
can answer (the two agent accounts, a sign-in it cannot find, the name the owner approves under, practice or real
work, one sentence about a new project, and two yes-or-no confirmations); everything else it answers from what it
finds and shows in one numbered list, any line of which the owner may ask to be asked about. What it settles:

1. The repository, and whether it belongs to an organisation; new project or existing one.
2. Which GitHub logins the agents use: a builder account and a reviewer account, different, and an optional second
   reviewer. The owner's approval never depends on a GitHub account.
3. Which model family is primary and which is secondary. With one family on both sides the kit says what is lost and
   goes on only on a yes. The model for each job is set in `jobs`; empty means the tool's own default.
4. How many cards at once (`parallel`, 2 by default), and whether specs are always reviewed or only risky ones.
5. Where the checks run: this computer or the machine in the owner's cloud account.
6. Practice or real mode.
7. The test command, the format command, the staging, verify and production commands, and the services the project
   uses with where each secret lives. Secrets go into the machine's secret store, never into the repository or a chat.
   `doctor` checks each connection.
8. Risky paths (seed list: sign-in, secrets, payments, billing, migrations, deploy files, public interfaces).
9. Limits: attempts (`max_failures`, 3 by default), review rounds (`max_review_rounds`, 3 by default), wave size
   (`wave_size`, 5 by default), lessons file (`lessons_max_lines`, 100 by default).

`main` is staging; `prod` moves only forward to a verified version. Set-up proves the test gate: it must pass on main
and fail on a planted fault, for each gate (one per build tool), and the project is proven only when every gate was. For
a new project it writes a starter with one passing test; it never writes starter code into a repository that has code.

### Release and rollback (step 12b)

After every landing the machine runs `staging_cmd` and `verify_cmd` for that exact version, with only the staging
secrets, and records the result on it; a failed staging pauses further landings until a later version verifies; after a second failure the machine opens
its own urgent card to repair it, the only change that lands meanwhile.
Production moves only forward, only to a version verified in staging, and only on the owner's record for it. If
production's verify fails, the machine rolls back by itself only when the release is recent (`rollback_minutes`) and no
task in the released range changes data; otherwise the page offers the owner the choice. A rolled-back version needs a
new record. If git refuses the push to `prod`, the page shows git's reason and says nothing was released; the next pass tries
again. The release commands are the project's own and run in a clean checkout of the version.

### Adopting a half-built project

- `factory adopt` writes the as-is report from the code and GitHub: what landed, what is open, the documents that name
  what the code lacks, and for each check whether it proves anything (none, pinned open, scripted, or real). It records
  the must-keep-working set and runs the project's gate twice on main to learn its time and whether it is flaky.
- Set-up on an existing project starts in observe mode: the factory's own gate reports and blocks nothing, the old
  process stays in charge, and the factory lands only its own files.
- Work in flight is left alone: only cards the queue opened, or that the owner names, count as the factory's.
- The cut-over (`factory cutover`) is a checked list of eight steps the page walks through, from freezing the old
  queue to protecting main; [How it works](../HOW-IT-WORKS.md#adopting-a-project-that-is-already-half-built) lists
  them. The factory checks each step and does none of the owner's.

### Work that is not a planned task

Anything that arrives becomes one card; the primary side sorts it once into one of five kinds: change, defect,
urgent, maintenance or small. Each kind runs a subset of the steps above with its own attempt bound (the table is in
`scripts/sfk/flow.py` and the reasons in the [stress test](STRESS-TEST.md)). The urgent kind is the machine's own: only
a card the machine opened (main red a second time, staging failed twice, or a release rolled back) takes it, one card for a run of failures; a model's reading of a report
never does. A landed acceptance case is never edited but can be retired by the case that replaces it.

### The change path

Every requirement has a stable id. Every task names the requirements it serves. A change pull request names the
requirements it changes, and `factory change impact` lists the tasks, cards and approvals that serve them. An id on
main is retired, never deleted. Stale gates are reopened by a new version voiding the verdict for it. One change of
requirements is open at a time.

### Skills and lessons

- **Skills** (`skills/flow/`): one page per job, installed into both model tools from one source by `factory install`.
  Each is at most 67 lines.
- **Lessons file** (`.factory/lessons.md` on main): the project's own learning, at most 100 lines, read into the
  matching prompts. Set-up writes it empty.

## 6. Requirements and their status

The steps' status is the flow table above, computed from the tests. The requirements below cut across the steps. Their
status is one of
three marks, the same versions as [the roadmap](../ROADMAP.md):

- **Implemented**: the code exists and tests through the real entry exercise it fully with stand-ins.
- **Partly implemented**: the code exists and is tested, but part of the requirement is not met until a real run:
  its behaviour depends on an outside system (a model tool, a GitHub feature, a container tool, a cloud account) that
  the tests replace with a stand-in, or a part is not built. The row says which.
- **Planned for** a named version (0.9.x, 0.10.0 or 1.0): no code does it yet.

A test holds that every test file named here exists; it does not hold that those tests exercise the row, which is the
reviewers' work. A real run must still confirm every row.

| Id | Requirement | Status | Held by |
|---|---|---|---|
| R1 | Builder and reviewer are different accounts; agents never merge; an agent's approval never counts as the owner's | Implemented | `tests/test_approvals.py`, `tests/test_attacks_owner.py` |
| R2 | What judges a change (settings, tests, skills, lessons) is read from main | Implemented | `tests/test_attacks_judge.py` |
| R3 | Every verdict is tied to one exact version; a new commit voids it | Implemented | `tests/test_attacks_verdict.py`, `tests/test_flow.py` |
| R4 | Attempts counted from GitHub history; a wait is not an attempt; the ladder ends in a parked card with a plain choice | Implemented | `tests/test_flow.py`, `tests/test_decisions.py` |
| R5 | The status page is computed from GitHub and main, names the main version and says when it is stale | Implemented | `tests/test_page.py`, `tests/test_page_order.py` |
| R6 | The owner approves by a record from the page's approval function, signed when a key is set | Partly implemented | `tests/test_approve_handler.py`, `tests/test_w14_records_reach_machine.py`; not yet run for real |
| R7 | In practice mode, a guard judges every tool call a Claude Code agent makes | Implemented | `tests/test_hook.py`, `tests/test_redteam.py` |
| R8 | In real mode, every agent runs in a container with no GitHub token, through the credential relay; the model tool's own sign-in copy is inside the container (practice mode runs the agents on the computer itself) | Partly implemented | `tests/test_sandbox.py`, `tests/test_relay.py`; not yet run for real |
| R9 | Every change and the page are scanned for secrets and private details | Implemented | `tests/test_leaks.py`, `tests/test_attacks_secrets.py` |
| R10 | Each release step receives only its own environment's secrets, from the owner's secret store | Partly implemented | `tests/test_services.py`; not yet run for real |
| R11 | The model tools start, end and report usage limits as the kit expects | Partly implemented | `tests/test_adapters.py`; not yet run for real |
| R12 | Skills are installed into both model tools from one source | Partly implemented | `tests/test_install.py`, `tests/test_flow_skills.py`; not yet run for real |
| R13 | Agents never take more of the machine than its memory, CPUs and disk hold | Implemented | `tests/test_budget.py` |
| R14 | Unplanned work is sorted once into five kinds, each with its own path and bound | Implemented | `tests/test_unplanned.py`, `tests/test_attacks_unplanned.py` |
| R15 | A half-built project is adopted in observe mode and handed over by a checked cut-over | Partly implemented | `tests/test_adopt.py`, `tests/test_w14_adopt.py`, `tests/test_cutover.py`; not yet run for real |
| R16 | The checks machine runs in the owner's cloud account, with no way in, a timer, an idle exit and a spend alert | Partly implemented | `tests/test_cloud_template.py`, `tests/test_machine_loop.py`; not yet run for real |
| R17 | Every run is recorded in a hash chain that shows any edit | Implemented | `tests/test_records.py` |
| R18 | The owner gets one short message a day | Implemented | `tests/test_summary.py` |
| R19 | A wave's measures are computed from GitHub and main | Implemented | `tests/test_report_wave.py` |
| R20 | The page flags a pull request older than two days or over 400 changed lines | Implemented | `tests/test_health.py` |
| R21 | The kit is published as a clean copy, without its history, after a check of what would go out | Implemented | `tests/test_publish_check.py` |
| R22 | The kit's core stays under a size ceiling that only the owner raises | Implemented | `tests/test_attacks_small.py` (its comparison with main's ceiling is skipped where `origin/main` is absent) |
| R26 | A card's next attempt is told what was already tried and failed, from lines only the runner writes | Implemented | `tests/test_w19_tried.py` |
| R27 | The wave report gives each card's cost: minutes and every token count its tools report | Implemented | `tests/test_w19_card_cost.py` |
| R28 | Stopping the runner stops every agent it started | Implemented | `tests/test_stop_stops_everything.py` |
| R29 | A quick check, when the project names one, runs before the full tests, and the builder is told to run it first | Implemented | `tests/test_w19_n2_fast_check.py` |
| R30 | The status page and doctor say what the factory knows of the code, from the code map | Implemented | `tests/test_w19_m7.py` |
| R31 | What a card learns about some files is kept as checked notes the owner approves, and shown to later cards on those files | Implemented | `tests/test_w19_notes.py` |
| R32 | A functional spec is kept as given, and a script gives its requirements stable ids | Implemented | `tests/test_functional_spec.py` |
| R33 | Each requirement is traced to the code by copied lines the plan check verifies, and the planner reads one bounded brief | Implemented | `tests/test_plan_trace.py`, `tests/test_plan_brief.py` |
| R34 | A contract has a design part, and the names it cites are checked against main when the spec is graded | Implemented | `tests/test_design_part.py` |
| R35 | A test tool's output is read from a profile file, held by recorded output | Partly implemented | `tests/test_gate_profiles.py`, `tests/test_profile_fixtures.py`; not yet run for real |
| R36 | A project has one gate per build tool, and a change runs the gates it reaches | Implemented | `tests/test_w21_g6.py` |
| R37 | Landed acceptance tests may run by reach, with a full run when due (every `full_run_hours`, by the checks machine's own pass) and before a release | Implemented | `tests/test_w21_g7_accept_scope.py`, `tests/test_w21_g7_full_run.py` |
| R38 | Set-up proves every gate the project has, each by a fault planted in the code it guards | Partly implemented | `tests/test_w21_g4.py`; not yet run for real |
| R39 | Servers are started and stopped by the kit from named recipes, never by an agent | Partly implemented | `tests/test_servers.py`, `tests/test_w21_agent_servers.py`, `tests/test_w21_servers_hook.py`; not yet run for real |
| R40 | A team's own pack, changed only by a change the owner approves, reaches agents as the project's own rules | Implemented | `tests/test_pack.py`, `tests/test_w21_own_rules.py` |
| R41 | The number of agents follows the work, and agents a dead runner left are ended | Implemented | `tests/test_agents_follow_work.py`, `tests/test_leftover_agents.py` |
| R23 | The plan conversation that turns an idea into a requirement | Partly implemented | `tests/test_flow_skills.py`: a skill the planning model follows (`skills/flow/plan-intake.md`) and checks in code; the conversation itself is the model's; not yet run for real |
| R24 | A per-call guard for the second model tool, as Claude Code has | Partly implemented | `tests/test_codex_hook_words.py`: the pre-tool hook for Codex is wired and tested with a stand-in, and not yet run against a real Codex, and until a real run shows it the guard for Codex rests on Codex's own sandbox and approval settings ([the known issue](../KNOWN-ISSUES.md)) |
| R25 | A check that a project's own instruction files let the factory write, and retiring the old process item by item | Planned for 0.10.0 | A person does both at adoption until then |
| R42 | Real work with two accounts through a GitHub App, so that the agents do not act under the owner's own sign-in | Planned for 0.10.0 | [the build plan](BUILD-PLAN-0.10.0.md) |
| R43 | Partial work areas for very large repositories | Planned for 0.10.0 | [the build plan](BUILD-PLAN-0.10.0.md) |
| R44 | The plan check reads plans and code in other languages | Planned for 0.10.0 | [the build plan](BUILD-PLAN-0.10.0.md) |
| R45 | A cost line on an approval given as a GitHub review | Planned for 0.10.0 | [the build plan](BUILD-PLAN-0.10.0.md) |

## 7. Non-goals

- **No hosted service.** The kit is an installed tool. It runs on the owner's computer or the owner's own cloud
  account; nothing runs on a server of the kit's.
- **No API billing by default.** The models run in their own tools, on subscriptions the owner already has.
  In real mode, API keys through the relay are an option the owner may choose ([practice mode and real mode](../../README.md#practice-mode-and-real-mode)).
- **No GitHub Actions in the process.** The kit's own check workflow starts by hand only; the hosted grading and
  landing paths were removed.
- **No second way of running work, no merge train of its own, no stand-alone merge-job loop.** Each was removed
  because the agreed process does not need it.
- **No fact-forcing guard.** Making an agent state the facts before it edits was tried and showed no effect.
- **No typed status.** No document holds a table of verdicts kept by hand.
- **Not a replacement for the owner's judgement.** The factory brings every decision to the owner; it does not make
  one on the owner's behalf, except a rollback the owner allowed at set-up.

## 8. Risks and how each is held

| Risk | How it is held |
|---|---|
| The kit has been tested with stand-ins for a real model tool, a real GitHub and a cloud account | The first real run is two tiny waves, one trivial task each, on a practice repository, on the owner's own computer, before any real project. The list of [what only a real run can show](../REAL-RUN.md) says what it must check. No real project uses the kit until the go-ahead ([ledger](BUILD-LEDGER.md)). |
| Every check so far was made by one model family | Recorded in the [build ledger](BUILD-LEDGER.md); the rule of two families is first met when the owner's other tool reviews a real run. |
| The in-memory GitHub is simpler than GitHub (no rate limits, no delays, simpler protection) | The differences are in the list of [what only a real run can show](../REAL-RUN.md), each with what to check. |
| Practice mode's guard can be got past by an agent that sets out to | Practice mode is for a practice repository only; the page carries a standing line; every practice approval is marked so. Real mode's container is the boundary. |
| Code under test can end the process or print a test result and pass the acceptance run | The other side's review of every build, and hidden checks where the checks run on a cloud machine. Listed in the [threat model](../../THREAT_MODEL.md). |
| The built-in secret scan misses some shapes (14 of 16 planted shapes were withheld on the page) | `secret_scanner: auto` uses gitleaks when installed; GitHub's push protection is recommended. |
| The kit is larger than the agreed process needs | A size ceiling that only the owner raises, held by a test; the first real run names what it never reached, as candidates for removal. |
| A limit set too early gets raised to make work pass | A change may not raise a ceiling, which a test holds; only the owner raises one, on main, and the ledger records the times one was guessed and raised. |
| In real mode on a subscription, each agent's container holds a copy of its own model tool's sign-in, which an agent set on it could read | Nothing else of the owner's is in the container; `sandbox.model_access: relay` with API keys keeps even that out, at a metered cost. See [practice mode and real mode](../../README.md#practice-mode-and-real-mode). |
| The cloud machine costs more than expected | A spend alert at 80 percent of the monthly amount the owner gives, and when the bill passes it. |

## 9. What only a real run can show

One list, with what to check for each item and what you would see if it is wrong, in the README:
[what only a real run can show](../REAL-RUN.md).

## 10. How the kit was built

Builders and reviewers built the kit in waves under one coordinator, and fresh agents then tested it in go-ahead
rounds. [The build ledger](BUILD-LEDGER.md) is the one record of that: the landings, the rounds with their counts, and
the rules the build broke with what each taught. Each wave's task list is a `BUILD-W*.md` file in this folder. The
go-ahead for a real run needs two rounds in a row that find nothing new, and has not been given.

## Decisions

Agreed by the owner, 22 to 25 Nov: the thirteen steps; two model sides; the owner approves every card; the primary side
reviews risky builds only; the secondary side's spec and build checks are checks, not approvals; logins are a pool set
at set-up; the kit is an installed tool; chat plus wizard; two builders; five tasks per wave; the plan chat asks until
the owner is satisfied; the factory owns the Master PRD, task list and README; every spec is buildable by a mid-level
builder; subscriptions only; no GitHub Actions; models on the owner's computer and checks on a machine per project;
`main` is staging, then `prod`; a security look on risky tasks; plain cards approved together; the owner promotes to
production and a failed check rolls it back; the primary drafts the next wave; explicit change handling. The
fact-forcing guard is not built: the trial it came from showed no effect, so nothing makes an agent state the facts
before it edits.

Decided by the coordinator at the owner's request: rolling waves; spec depth by risk; the ladder; limits of three.

Changed by the stress test of 25 Nov (reasons in [STRESS-TEST.md](STRESS-TEST.md)): how the owner approves; status on
the page instead of tables rewritten on main; counters from history; the five paths; the adoption order. Decided by the
owner after it: agents use two GitHub accounts, builder and reviewer; every approval is a record made on the page; the
factory takes over the half-built project's Master PRD, tasks and status; GitHub Actions is removed, in the kit first
and in the half-built project at cut-over; the machine may roll production back by itself, only soon after a release
that changed no data; the machine runs in the owner's existing cloud account. Hidden acceptance checks written by the
primary side, so the side that builds does not write its own judge (they run only where the checks run on a cloud
machine, from the folder set-up names there); the goal is measured through
staging; limits are countable; a hold carries a deadline; items waiting on the owner are capped and the queue stops at
the cap; the deploy step runs fixed kit code; each approval can carry the owner's signature over the item and its
version.

Decided by the owner on 25 Nov, later: the daily summary is on; the whole factory is built here first, wave by wave.
The kit is published as a clean copy with a fresh history ([how](../PUBLISHING.md)); the first real run is two tiny waves,
one trivial task each, on a practice repository on the owner's own computer, before any real project; no real project uses the kit until
the go-ahead has been given, which is still to come.

Removed since the first draft: the kit's second way of running work, its own merge train, the hosted grading
and landing paths with every workflow template, and the stand-alone merge-job loop. A project being adopted
lands through its own queue until the cut-over.

Open: narrowly scoped tokens for the two agent accounts and GitHub's own branch rule (both are on the list of
[what only a real run can show](../REAL-RUN.md)); whether plain cards are approved together or landed after a
waiting period unless held.

## Glossary

The terms of the kit are defined once, in [How it works](../HOW-IT-WORKS.md#glossary).
