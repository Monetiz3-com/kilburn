# How it works

> **Kilburn**: From functional spec to finished software.

This page gets you every step of the pipeline the [README](../README.md) shows in one picture, for an owner or an
engineer. It follows a project from set-up to production, then the paths that are not the planned one: a changed
requirement, an urgent fix, and a project that is already half built. Each step says what happens, who acts, what you,
the owner, see, and what your factory does when something goes wrong. The glossary at the end defines the words the
other pages use.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

## The actors

| Actor | What it is | What it may do |
|---|---|---|
| **You, the owner** | A person, not assumed to be technical. You approve under a name the settings list as an owner; it need not be a GitHub login, and it is never an agent's account. | Answer questions, approve on the page, release, choose what happens to a parked card. |
| **The planning side** | One model family (Codex, by default), running in its tool on your subscription. Called the primary side in the settings. | Plan, write the Master PRD and the tasks, review specs, review risky builds, sort unplanned work, draft the next wave. |
| **The building side** | The other model family (Claude Code, by default). Called the secondary side. | Write specs, build, check specs and builds. |
| **The scripts** | The kit's own code, with no model, in two loops: **the runner** (`factory run`) and **the checks machine** (`factory machine --loop`). | The runner starts agents on cards and proposes lessons. The checks machine tests every change, lands what you approved, opens the next cards, stages and releases, and writes the status page. |

The agents act through two GitHub accounts: a **builder** account for what they write and a **reviewer** account for
their reviews. They must be different, and neither can be you. An agent never merges: landing is done only by the
checks machine, under the landing account. Which accounts each mode needs is said in one place: the README's
[what it needs](../README.md#what-you-need).

Three rules hold everything below together:

- **Every hand-off is a state anyone can read**: a label, a pull request, a review, a check, a file on main, or one of
  your approval records. No step waits on a chat message or a file on one computer.
- **Every verdict is tied to one exact version** of a change. A new commit voids it.
- **What judges a change is read from main**, never from the change: the settings, the tests, the skills and the
  lessons.

## What it does for you

- **You decide in plain words, on one page.** The status page lists what waits for you first, each item with the
  exact version it is about, and a button or a single line to copy for each choice. Choices are named in words, never
  as commands.
- **You approve every build that lands, and every release.** The plan, each wave, plan changes, lessons, and
  the specs whose risk the table gives to you (spending money, by default) wait for you too. Plain changes can be approved together.
- **You never carry messages between agents.** Every hand-off is a state on GitHub or on main that anyone can read.
- **Work that cannot be done stops and asks.** A task that keeps failing is parked with a choice; the rest goes on.
- **A failed attempt teaches the next one.** Each new attempt is told what was already tried and failed: the failing
  check's own line, the newest three, written by the runner and believed only from its account.
- **A quick check comes before the full tests.** If you name one quick command (`fast_check_cmd`), the builder is told to
  run it first and before it pushes, and the gate runs it before the full tests, so a broken build is told so early.
- **You see what the factory knows of your code.** When the code map is on, the status page and `factory doctor` say,
  in a few plain sentences, how many parts the code has, the largest, those with no test found and how much was not
  read.
- **You see what each card cost.** The wave report gives each card's attempts, review rounds, minutes and the tokens its
  model tools reported, or says that none were reported.
- **It runs on the subscriptions you already have,** in practice mode and in real mode alike.
- **Releases are checked and undone.** With a staging command set, each landing is verified on staging; production
  moves only on your record, and with a rollback command set it rolls back by itself when the release is recent and
  changed no data.
- **What a card learns about the code is kept.** What a card learns about some files is kept as short notes the
  factory checks, which you approve in a batch, and a later card working on those files is shown them, marked when
  the file has changed since.
- **It gets better from its own misses.** A miss seen on two cards becomes a lesson you approve, read by every later
  prompt of that kind.
- **You can adopt a project already under way.** The factory watches beside your old process, lands only its own settings and plan
  files, and takes over landing step by step when you cut over.
- **A functional spec is traced to the code.** A business document is kept as given, each of its requirements gets an
  id by a script, and before tasks are cut each requirement names the files it touches with a line copied from each,
  or says nothing exists for it yet; the plan check refuses a file or a line that is not on main.
- **A technical spec says what it touches, and the names are checked.** Its design part lists what changes, what is
  added and what it follows; each file and name cited under changes and follows must be on main when the spec is
  graded.
- **One gate for each build tool.** A project with several build tools has one gate for each, with its own folders,
  command and time limit; a change runs the gates its files reach, and main's own full run runs them all.
- **Your team's own ways, in packs you approve.** A pack on main holds the project's own skills, conventions, test
  runners, server recipes and glossary; it changes only through a change of its own that you approve. Its text reaches
  an agent as the project's own rules, which add to what the kit asks and lift nothing; a test-runner profile changes
  how the gate reads tests, so read it as a change to the gate.
- **The number of agents follows the work,** between a least and a most you set, by the cards waiting and the memory
  free now; agents a stopped or dead runner left behind are ended before anything new starts.

## Set-up (step 0)

You open the planning tool in a new empty folder, give it your project's path, and talk to it; it runs `factory setup` for you and answers the
technical questions from the repository. Set-up looks at the repository first (its commits, source files and build
files decide whether it is new or existing), shows one numbered list of what it found and will do, and asks you only
what an owner can answer: the two agent accounts, a sign-in it cannot find, the name you approve under, practice or
real work, one sentence about a new project, and two yes-or-no confirmations (and, only if they arise, whether one
model family may do both sides and whether to accept a gate whose tests were not proven). You may type the number of any line of
its list to be asked about it instead. Everything else it answers from what it finds or takes the stated default (the
[Master PRD](program/PRD.md#set-up-step-0) lists every setting it writes). Set-up never asks for a password or a key,
never writes starter code into a repository that has code, and never touches an existing project's README.

What set-up does, in order:

1. Writes the settings (`.factory/config.json`): the accounts, the two model families, practice or real mode, where
   the checks run, the test and format commands, the release commands, the risky paths and the limits (three
   attempts, three review rounds, five tasks to a wave).
2. Checks the two families. If one family would build and review, it says what is lost (a model would grade its own
   family's work) and goes on only on your explicit yes.
3. For a new project, writes a starter with one passing test.
4. **Proves the test gate.** A project with several build tools gets one gate for each, found in its build files.
   For each gate, set-up runs its tests as they are, then breaks the code that gate guards on purpose in a scratch copy
   and runs them again. The tests must pass the first time and fail the second, and the project counts as proven only
   when every gate was; a gate that could not be proven stops set-up with its name, unless you accept it in plain
   words. A source file no gate guards is counted and said, and asks nothing. If the proof fails it says what happened
   (too slow, servers did not start, command not found, tests failed) and leaves no file behind.
5. Opens one pull request with the settings, makes the labels and the status page issue, and prints what is left for
   you, one sentence each: tokens to set, an administrator to ask, the pull request to read and merge yourself.

You merge that pull request. From then on, `factory doctor` checks each account's token, each model tool and its
sign-in, and says what is and is not protected. `factory install --tool NAME` puts the skills for each step where
each model tool reads them.

## The steps

```mermaid
flowchart TD
    subgraph Plan["Plan (step 1)"]
        A[1a Requirement] --> B[1b Master PRD and architecture] --> C[1c Tasks for the next wave]
    end
    C --> OK1{{You approve the plan and the wave}}
    OK1 --> Q[5 Queue opens a card]
    Q --> S2[2 Spec] --> S3[3 Spec check] --> S4[4 Spec approval]
    S4 --> D6[6 Dispatch] --> B7[7 Build] --> G8[8 Gate] --> C9[9 Build check]
    C9 -->|risky| R10[10 Review by the other family]
    C9 -->|plain| OK2
    R10 --> OK2{{11 You approve}}
    OK2 --> L12[12 Land and verify on staging]
    L12 --> OK3{{12b You release}}
    OK3 --> P[Production, verified]
    P --> L13[13 Learn]
    L13 -.->|next wave| C
    S3 -. fails .-> S2
    S4 -. fails .-> S2
    G8 -. fails .-> B7
    C9 -. changes asked .-> B7
    R10 -. changes asked .-> B7
```

A failed check returns the work to the step that made it: steps 3 and 4 send it back to the spec (2); steps 8, 9, 10
and 11 send it back to the build (7). The [flow table](FLOW.md) names the tests that prove each step and is written by
a script from the tests that pass.

### The steps at a glance

Thirteen steps run from plan to learn, numbered as the owner agreed them; set-up comes before them, step 1 has three
parts, release follows landing, and a changed requirement takes its own path (C).

| # | Step | Who | What comes out | What stops a bad result |
|---|---|---|---|---|
| 0 | Set up | You answer; the planning side asks | The settings, as one pull request; labels, the status page, a starter project if new | Your tests must pass on main and fail on a fault planted on purpose, or set-up refuses |
| 1a | Plan: requirement | Planning side; you answer | The requirement, written down | The plan check refuses a plan with an open question |
| 1b | Plan: PRD and architecture | Planning side; the building side checks | The Master PRD with requirement ids, the architecture, the services, as a pull request | A requirement no task serves is refused; you approve that exact version |
| 1c | Plan: tasks | Planning side | The next wave of tasks, every field filled | A task with no undo line, no size, or too large a size is refused; you approve the wave |
| 2 | Spec | Building side | A spec pull request: manifest, contract, acceptance tests that fail by running | A spec whose tests do not fail first, or a risky spec with an empty section, is refused |
| 3 | Spec check | Building side, as the reviewer account | One review of the exact version | A review counts only on the version it read |
| 4 | Spec approval | Planning side: every spec in a project set-up made, otherwise risky ones only (`spec_review`); you too when the risk table asks for the owner | The approved spec, landed on main | An unreviewed spec never reads as approved |
| 5 | Queue | Checks machine, after each landing | A card for each task whose dependencies have landed | Never two cards for one task, never two live cards on the same files |
| 6 | Dispatch | Runner | An agent at work in its own worktree | The computer's memory, CPU and disk budget; a usage limit holds only its own side |
| 7 | Build | Building side | A build pull request | A change outside the spec's files is refused |
| 8 | Gate | Checks machine, in a clean copy of the exact version (out of the builders' reach only when it is a separate machine) | A pass or a fail on the exact version | Main is tested alone first; a red main is never counted as the task's failure |
| 9 | Build check | Building side, as the reviewer account | A clean check on the exact version | A new commit voids the check |
| 10 | Review | Planning side, risky work only | An approval or a change request | A second model family reads it, with a security look |
| 11 | Approve | You | Your record for the exact version | Only your record counts, never an agent's approval |
| 12 | Land | Checks machine | The change on main, the page refreshed, staging verified | A failed staging pauses every further landing; after a second failure the machine opens its own repair card, the only change that lands meanwhile |
| 12b | Release | You approve; the checks machine acts | Production on a verified version | Production moves only forward, only to a version staging verified; it rolls back by itself when that is safe |
| 13 | Learn | Runner proposes; you approve | One lesson line, a wave report | A lesson needs the same miss on two different cards |
| C | Change | Planning side; you approve | A plan change, as a pull request | A requirement id is retired, never deleted; only the tasks that serve it go stale |

### 1a. Plan: the requirement

**What happens.** The planning side asks you, in rounds, what you want, until nothing is open. On a project that
already has code, it reads the facts `factory adopt` recorded first. When the work arrives as a functional
specification (a business document with no file names), it is kept as given under `docs/plan/functional/`, and
`factory plan ids FILE` gives each of its requirements an id and one line in the Master PRD. A second run gives the
same ids; a requirement whose words changed keeps its id and is reported as changed, so the change path follows it.

**Who acts.** The planning side asks; you answer. The conversation itself is a skill the model follows, not code.

**What you see.** Plain questions, one at a time. Until a plan is approved, the page says the plan is not written yet.

**What can go wrong.** A requirement with an open question. `factory plan check` refuses it and names the file and line.

### 1b. Plan: the Master PRD and the architecture

**What happens.** The planning side writes the Master PRD, with a stable id for every requirement, the architecture
and the outside services the project needs. The plan is opened as a pull request; the building side reads it as a
checker.

**What you see.** The plan as one item on the page, with its exact version, to approve.

Before tasks are cut, each requirement is traced to the code (`docs/plan/trace.json`): the files it touches, each
with a line copied from the file, or the words "nothing exists for this yet" with what was searched for. `factory
plan brief` gives the planning side, in one bounded text read from main, the requirements, the trace, the code map's
top level, the notes and lessons for the areas the trace names, and the team's glossary.

**What can go wrong.** A requirement that no task serves is refused with its id. The plan check refuses a traced file
that is not on main, a copied line that is not in it, and a task whose files lie outside its requirement's trace
without a reason. A copied line proves the file is real, not that it is the right one, and the plan screen says so.
A plan you have not approved for its exact version does not land.

### 1c. Plan: the tasks

**What happens.** The planning side cuts the next wave into tasks (`wave_size`, 5 by default), each with every field filled: the
outcome, the files it may touch, what it must not do, its size, how to undo it, and the requirements it serves.

**What you see.** The wave, to approve.

**What can go wrong.** A task with no undo line, no "must not", no size or too large a size is refused by the plan
check. An acceptance line that names no test, no command in backticks and no `check: <name>` is said so on the page and in `plan check` (`plan_acceptance`: `note`, the default), or refused when it is new (`refuse`); a spec's own acceptance lines are refused either way.

### 2. Spec

**What happens.** When a card is opened (step 5), the building side writes a spec pull request: a manifest
(`task.json`, naming the files the build may change), a contract, and acceptance tests that **fail by running** before
the work exists. A risky task fills three more sections. The contract has a design part (`spec_design`, on by
default): short lists of what exists and will change, what is added, which existing code it follows, what data
changes shape and where its tests live, one file or name per line. The spec writer runs the new tests before it
pushes, and the failure log goes with any retry.

**What can go wrong.** A spec with no acceptance test, tests that pass before the build, tests that import the code
they judge, or a risky spec with an empty section is refused by the grade and goes back to the writer. When the code
map is on, the spec is also held to main: its paths must exist (or be listed as files its task creates), and each file
and name under changes and follows must be found in the file on main, or the spec is refused with the nearest real
name. Where the map only counts a language, it says it cannot tell and refuses nothing.

### 3. Spec check

**What happens.** The building side, as the reviewer account, reads the spec cold, on its exact version, with the slice
of the code map the spec touches, and posts one review that starts with its role.

**What can go wrong.** A review on an older version does not count. A change request sends the spec back to step 2.

### 4. Spec approval

**What happens.** In a project Kilburn set up, a second model family approves every specification except a small or
urgent card's and reviews every risky build. Set-up writes the settings that land work through the checks machine, and
there the planning side reviews every spec. Three exceptions: the manifest of a small or urgent card lands by itself,
without a review; an owner who allowed one model family at set-up has that review made by the same family; and in a
settings file written by hand in person mode, `spec_review` decides: risky specs only by default, or always, or never.
You approve a spec as well only when the risk table asks for the owner (a spend label, by default).

**What can go wrong.** An unreviewed spec never reads as approved. A spec that is not approved does not land, and no
build starts on a task whose spec has not landed.

### 5. Queue

**What happens.** The checks machine, after each landing (or `factory queue`, run by hand), reads the approved wave
file on main and opens a card
for each task whose dependencies have landed, up to the number of builders (`parallel`, 2 by default).

**What can go wrong.** It never opens two cards for one task, and never two live cards on the same files. Running it
twice opens nothing new.

### 6. Dispatch

**What happens.** The runner starts a free agent on the card, in its own git worktree. How many run at once follows
the work: between the fewest (`agents_least`, 1 by default) and the most (`parallel`), as many as there are cards
waiting, but never more than the memory free now, the CPUs and the free disk hold. The page repeats the runner's own
count and when it was worked out. Every agent is written down when it starts; a runner that died leaves its agents to
the next runner, which ends them before its first tick and says how many. The servers an agent's run needs
(`agent_servers`) are started by the kit before the run and ended after it; an agent may not start one itself.

**What can go wrong.** A card with no free slot waits; it is not a failure. A usage limit on one model tool holds only
that side; the other side goes on, and when the tool prints the time its limit resets, the card waits until then. A
usage limit, a lost sign-in or a lost network is a named wait, and uses no attempt. In real mode with agents in a
container, a container tool that does not answer starts nothing and blames no card.

### 7. Build

**What happens.** The building side builds inside the files the spec named and opens a build pull request. Every
role's prompt carries its skills and the project's lessons, read from main. When the project names a quick check
(`fast_check_cmd`), the builder is told to run it first and again before it pushes. Before it builds, a normal build of a task with paths is asked, in one extra read-only model run, to say what it relies on and to name the places in the code that use what the task changes (the read-back, `readback`, on by default; not asked for a small or urgent card or again for a re-cut). The kit checks each named place against `main` and the code map and shows the builder's own words, as data, to the build and to its reviewers; a builder that names a place the code does not show is asked once more, and then you choose to accept or drop. The files the map adds are shown, never held against the build.

**What can go wrong.** A change outside the spec's files is refused, and the builder tries again within its attempts.

### 8. Gate

**What happens.** The checks machine tests main alone, once per version. Then it grades the change on its exact version, in a
clean copy, with no token or model key: the quick check first, when one is set, so a build that breaks it is told so
before the full tests run; then the project's tests, the landed tasks' acceptance tests, and this task's. A
project may have several gates (`gates`), one per build tool, each with the folders it guards, its command and its
time limit; a change runs the gates whose folders it touches and those of the files that import them, and every gate
when the code map cannot tell, when a build or settings file changes, or when a file is deleted or renamed. With
`accept_scope: affected`, only the landed acceptance tests the change reaches run (the default `all` runs every one);
then the kit runs the acceptance tests a second time on its own, to catch a build that ends the run early, prints a result line or loads a plug-in that decides the result (`rerun`: `report`, the default, says in the grade's log what it would have refused and refuses nothing; `acceptance` refuses a change whose acceptance test does not pass it; `all` also runs the project's own suite a second time; `off` does not run it). For the engineer: the second run is in a fresh copy made from git's objects, with the project's own test settings and plug-ins left out where the runner allows it, and its result is read from a report file the kit chose, never from printed text; it does not stop a test in the copy that rewrites its own result, which needs the separate checks machine. Then the checks machine's own pass (never a timer of its own) runs everything on main when it is due: every
`full_run_hours` (24 by default), again when main moved after a failure, and before a release.
How a test tool's output is read (ran, did not run, failed, did not compile) is a profile, a file under `profiles/` or
in the project's pack, each held by what its tool prints (recorded from the real tool). The servers a gate needs are
started by name from a recipe in the project's pack (`gate_servers`) and stopped in every case. When the checks run on your own computer
(the default), the grade runs there too, where practice-mode builders run as your user; in practice mode, only a
separate checks machine is out of the builders' reach. Hidden checks, written by the planning side and never seen by the
builder, run in the grade of every behaviour or fix build whenever `hidden_checks_dir` is set. Set-up sets it when the
checks run on a cloud machine; the folder must exist there, or each such build is graded "not run". `factory hidden
sync` copies the checks into it. When the checks run on your computer, set-up leaves it unset, because the builders
could read the folder.

**What can go wrong.** A failing grade sends the card back to the build, as one attempt. A red main is not run and is
never counted as the task's failure; the card waits. If main is red a second time, the checks machine opens its own urgent
card to fix it: one card for a run of failures, named for the first version that failed, so the repair's own
landing, still red, opens no second card (see [work nobody planned](#work-nobody-planned-the-urgent-fix)). A judging command that always passes is refused.

### 9. Build check

**What happens.** The building side, as the reviewer account, checks the change on its exact version. For a plain build
a clean check is the last look before you.

**What can go wrong.** A new commit voids the check. A change request sends the card back to step 7, as one review
round, when it names a blocker: a `Blocker:` line with the requirement the card serves (or a guarantee it builds on), a file and a line of a changed file, what actually happens and what was expected. A change request of remarks with no such line is not sent back and is not an approval: the same reviewer is asked once more to name a blocker or approve, a second one goes to you to accept or drop, and its remarks are kept as optional suggestions on one follow-up card. A nit written as a blocker line still costs a round ([KI-78](KNOWN-ISSUES.md)). With `plain_builds_checked_by_other_family` on, the other model family checks a plain build too, at the cost of one more model run for each. The setting `max_review_rounds` sets the rounds a card gets, and the review by the other model family adds one more: with the default of three, a card is judged four times at most. An automatic re-cut of the card gives it fresh attempts, not fresh rounds; only your "simpler" gives a fresh set. A card that still does not pass is parked for you.

### 10. Review (risky builds only)

**What happens.** A build is risky when its card carries a risk label or it touches a risky path from the settings
(sign-in, secrets, payments, migrations, deploy files and the like). The planning side, the other model family, reads
it with a security look.

**What can go wrong.** Without a second reviewer account or a second family, a risky card goes to you rather than
through one AI twice.

### 11. Approve

**What happens.** You approve on the status page. Only your record for the exact version counts; an agent's approval on
GitHub never does. Plain cards that are ready can be approved together.

**What you see.** The page lists what waits for you first, each item with its exact version and the looks it had
("checked by two different AIs", "checked by one AI"). In real mode you click the button on the page. In practice mode the page has no buttons: you type one line in a terminal for each approval (a `factory approve-local ...` line, which asks you to type the item's name), and its record carries the mark of your command.

**What can go wrong.** If the change moves after you approved it, the approval no longer applies and the card goes
back through the gate.

### 12. Land

**What happens.** The checks machine lands what you approved, refreshes the page, then deploys the new main to staging and
verifies it (`staging_cmd`, then `verify_cmd`), recording the result on that version.

**What can go wrong.** A failed staging pauses every further landing until a later version verifies. The checks machine
tries a failed staging once more by itself; if it fails a second time, the machine opens its own urgent card to repair
it, and that card is the only change that lands while the rest wait. The page says landings are paused, why, and which
card is the fix.

### 12b. Release

See [release, verification and rollback](#release-verification-and-rollback).

### 13. Learn

**What happens.** When the same miss is seen on two different cards, the runner opens a pull request of its own kind
with one lesson line (`propose_lessons`, on by default; `factory learn` shows the same proposal without opening it), which takes the same check and approval path as any card. Once on main, the
lesson is read into every later prompt of that kind. When a wave closes, `factory report --wave N` computes its
measures from GitHub and main: hours from card to main, attempts, review rounds, your decisions and reverts, and, from
the run records, each card's minutes and the tokens its model tools reported (cache reads and writes included), or
that none were reported. A wave is reported as closed when each of its tasks has landed, been dropped or been carried over, even if its target measure was missed. Its goal is a separate line. When the wave file names a `goal_check`, the checks machine's own pass runs the journey and the deliberately wrong control once on the delivered version, in a clean checkout, and records `verified`, `failed` or `awaiting evidence` (a check that could not run is tried again after a while); the report shows that record for the current delivered version only, beside the measure's own verdict (met, missed or unknown), and says plainly when the two disagree. When it names none, the goal line says `not checked by the kit`, and for a wave with a measure `not checked by the kit (the measure says met)` (or `missed`, or `unknown`): that is the measure's word and not a check of the goal, so read the measure line ([KI-75](KNOWN-ISSUES.md)).

Notes about the code work the same way. A builder or spec writer may add a few `Notes:` lines to its pull
request, each a short fact about named files at a named commit. The merge job refuses a note that is not in that form,
names a file or commit that is not there, or holds what the leak scan holds back, and the build checker is told to keep a
note only if the diff supports it. After the card lands, its notes are proposed in a change of the lessons kind that you approve. A later
card whose paths cover those files is shown them as data, marked when the file has changed on main since, and left
out when the file is gone.

**What can go wrong.** A miss seen once proposes nothing. The lessons file is held to a size (`lessons_max_lines`, 100 by default).

## When a task keeps failing

```mermaid
flowchart LR
    T[Three attempts, each with the evidence of the last] -->|still failing| R[The planning side re-cuts the task once]
    R -->|still failing| O[The other model family tries once]
    O -->|still failing| P[Parked: you choose]
    P --> D[Drop it for now]
    P --> S[Accept a simpler version]
    P --> M[Allow more effort, once]
```

Attempts are counted from GitHub history, not from a counter an agent could edit. Each new attempt is told what was
already tried: the runner keeps, in the card's state, the failing check's own line for each failed attempt (the
newest three for each side, a path on your computer withheld) and gives them to the next agent as data, not as
instructions. A line in a comment by any other account is not believed. Everything else goes on while a card is
parked. If you drop work another card needed, the page lets you restore it. You answer a parked card on the
page; `factory release-card N --choice ...` answers one from a terminal only on a project with no page issue, which set-up always
makes.

## Release, verification and rollback

```mermaid
flowchart LR
    M[Landed on main] --> ST[Staging deploy and verify]
    ST -->|verified| W{{Waits for your release}}
    ST -->|failed| PA[Landings paused: tried once more, then only the machine's repair card lands]
    W -->|your record| PR[Production deploy and verify]
    PR -->|verified| OK[Production on that version]
    PR -->|failed, recent, no data change| RB[Rolled back by itself]
    PR -->|failed otherwise| CH{{You choose: roll back now, or leave it}}
```

`main` is staging. `prod` is a branch that moves only forward, only to a version staging verified, and only on your
record for that exact version. With several gates or `accept_scope: affected`, a release is also not offered until
the full run has passed on that exact version. The checks machine then runs `production_cmd` and `verify_cmd`, with only the production
secrets in reach. If verification fails, it rolls back by itself (the branch and `rollback_cmd`) only when the release
is recent (`rollback_minutes`, 30 by default) and no task in the released range changes data. Otherwise it stops and
the page gives you the choice. A version that was rolled back needs a new record to go out again. A release that rolls
back also opens the checks machine's own urgent card. If git refuses the push to `prod` (a protected branch, say), the
page shows git's own reason, says nothing was released and what to do (let the machine's account push to `prod`, or,
when production moved on without the factory, decide yourself; nothing is forced), and the next pass tries again.

The release commands are your project's own; they run in a clean checkout of the version, never in a working tree.
Each release step receives only its own environment's secrets, from the secret store you name, never from the
repository or a chat.

## A changed requirement (the change path)

Every requirement has a stable id, and every task names the ids it serves. When you want something different, the
planning side writes the difference as a plan change: a pull request that names the requirements it changes. You
approve it once.

`factory change impact` lists, for each changed requirement, the tasks, cards and approvals that serve it. Only those go
stale: their verdicts are voided and their cards are sent back, and everything else carries on. Not every edit does this today: an approved card is not sent back when an existing requirement is newly assigned to its task, or when the task's must-not line, undo line, dependencies or risk change; send it back by hand ([KI-71](KNOWN-ISSUES.md)). An id that was on main
is retired, never deleted, so the tasks that served it can always be found. A landed acceptance test is never edited;
a new one can retire it by naming it. One change of requirements is open at a time; a second waits and says for which.

## Work nobody planned (the urgent fix)

Anything that arrives without a plan (a remark, a report, a failed check, an outside change) becomes one card. The
planning side sorts it once into one of five kinds, and each kind runs its own part of the steps with its own bound:

| Kind | When | Path |
|---|---|---|
| Change | You want something different from the plan | The change path above, then the next wave |
| Defect | Landed behaviour does not match its requirement | A test that fails by showing the fault comes first, then spec, build, checks, your approval |
| Urgent | Main is red, staging failed twice, or a release rolled back | Its spec lands with no spec review, so the build starts at once; the build is still gated, checked and approved by you; it may touch only the files its card names; one attempt, then you |
| Maintenance | No visible outcome: an upgrade, a refactor, a flaky test | The usual steps against a measurable target; one per wave |
| Small | Wording or documents only, at most three files, nothing risky | Build, gate, your approval, land; one attempt, then it is sorted again as a change |

The urgent path is the checks machine's own. Only a card it opened itself (when main is red a second time, staging
fails twice, or a release rolls back) takes it. A model's reading of a report never starts it; a card a model sorts as urgent is treated
as a defect.

## Adopting a project that is already half built

A project that already has code, its own checks, a merge queue and open pull requests is taken over in observe mode,
beside the old process, and handed over step by step.

```mermaid
flowchart LR
    I[Install: nothing of the project's changes] --> S[Set-up: asks only what it cannot find]
    S --> A[Adopt: the as-is facts and measured settings]
    A --> O["Observe: the old process lands; the factory lands only its own plan and lessons changes (you merge the settings change yourself)"]
    O --> CO[Cut-over: a checked list on the page]
    CO --> F[The factory lands]
```

1. **Install and set-up.** `factory install --tool claude-code` (and the same for the other tool) leaves the project's own instruction file, its skills and its checks
   alone. Set-up asks only what it cannot find, and starts the project in observe mode.
2. **Adopt.** `factory adopt` writes the as-is facts from the code and GitHub: what landed, what is open, which
   documents name what the code lacks, and for each existing check what its command is known to do (none, pinned open,
   asserts nothing, scripted, or runs something: the last says only that the command starts something the kit could not class, as no list of this kind is complete). It records the set of things that must keep working, runs the project's tests twice on main
   to learn their time and whether they are flaky, and proposes what it measured in a settings pull request.
3. **Observe.** The old process stays in charge. The factory's gate reports and blocks nothing, and the factory lands
   only its own plan and lessons changes (you merge the settings change yourself). Work already in flight is left alone: only cards the factory opened are its own. An approved change waits, and the page says it lands after the cut-over.
4. **Cut over.** `factory cutover` walks a checked list, and the page shows where it stands. Only the old agents'
   open pull requests (those of the accounts you named as `old_agent_accounts`) hold it up; a person's open pull request
   does not. As advice, finish each old pull request through the old process, close it, or keep it as a person's, which the
   factory treats as a person's (notes only):
   1. the old queue is frozen: no change carries its label;
   2. the old queue's last run has finished (if the project has its own workflow that merges or pushes on a timer,
      set-up says so, and these first two steps are not done until that workflow is no longer on main; one only
      switched off in GitHub's settings does not count);
   3. the old agents have stopped: they have no open changes;
   4. the cut-over version is written down;
   5. the approver rule is moved to your records;
   6. the old checks are switched off in the branch protection;
   7. the factory lands, by a settings change on main (`lander: factory`);
   8. main is protected the way the factory needs it.

   The factory checks each step from GitHub and does none of yours. It stops at the first step that is not done and
   says who must do it. The way back is stated: run set-up again so the old process lands, put the old checks back in
   the protection, and give the old queue its label again.

Not built: a check that the project's own instruction files let the factory write, and retiring the old process item
by item. A person does both.

## Practice mode and real mode

A project is in practice mode until you say otherwise. In practice mode the agents run as you, and a guard reads every
tool call of a Claude Code agent (for Codex the kit's hook is wired and tested with a stand-in, and not yet run against a real Codex, so its guard rests on Codex's own sandbox and approval settings: see [CODEX.md](CODEX.md)); it stops the common mistakes, not
an agent set on getting past it. In real mode, by your recorded choice (`factory choose where this-computer`, approved
on the page), agents can run on this computer as you, with the reach of your account; otherwise every agent runs in a
container that holds no GitHub token and no approval folder, and of your sign-ins only its own model tool's; it acts on
GitHub only through a relay, for its own card and role. The container's image is yours to build (`sandbox.image`);
Kilburn does not build one yet. It must hold `python3`, `git` and the two model tools, and whatever your project's own
build and tests need, since the agents build and run the quick check there.

With agents on this computer, `factory doctor` says so, and says what the choice means here; for example, with the
checks on this computer and no signing key:

```
ok      real work: agents run on this computer, by your recorded choice
NOTE    Agents run on this computer, with the reach of your account (your files and sign-ins).
NOTE    An agent here could also act as the runner's GitHub account, whose token is on this computer: it could write the runner's own notes on a card, such as attempt counts; it cannot approve or land work.
NOTE    Your approvals are not protected from the agents here: no signing key is set.
NOTE    The checks run here, as you: the token that lands work is on this computer, so a test can read it.
NOTE    The tests of a change run as you here and are not isolated from each other.
```

The page and the runner's start say the same sentences.

What each mode protects is explained once, in the README's [practice mode and real
mode](../README.md#practice-mode-and-real-mode); what each needs, in [what it needs](../README.md#what-you-need); the
threats and their controls, in the [threat model](../THREAT_MODEL.md).

## Where the checks run

Set-up asks where tests, landing and releases run (`checks_on`):

- **On your computer** (`runner`, the default). The runner loop and the checks machine both run where the models run.
  Start each in its own terminal: `factory run` starts agents on cards, `factory machine --loop` tests, lands and
  refreshes the page, and stops by itself after `machine_idle_minutes` quiet minutes. Your computer must be on for work
  to move.
- **On a machine in your own cloud account** (`machine`). One small machine with no way in, which a timer switches on
  every hour and which switches itself off when it has had nothing to do. It holds the landing account's token and the
  release roles, and reads the project's secrets from your cloud account's store; the builders cannot touch it, so hidden checks stay hidden. The status page is
  served behind your cloud account's sign-in, and its buttons call one small approval function that can only write a
  record into a write-once store; the machine reads the records on its next pass. A spend alert tells you when the
  month's forecast passes the amount you gave. The template is `cloud/machine.json`, described in
  [MACHINE.md](MACHINE.md); it has not been run in a real account.

The models always run on your computer. In practice mode they use your subscriptions' sign-ins; in real mode they use the same sign-ins, each
agent's container holding a copy of its own tool's only; the credential relay can instead make their calls with each
provider's API key (an option, metered) ([what it needs](../README.md#what-you-need)).

## The status page and the daily summary

`factory page` writes the page from facts computed from GitHub and main, never typed by hand. It names the main
version it read and says when it is stale. What waits for you comes first, each item with its exact version and its
choices named in words, never as commands; then what is in progress, what waits and why, and what landed. When the code map is on, the page also says, in a few
plain sentences, what the factory knows of the code (how many parts, the largest, those with no test found, how much
was not read), and `factory doctor` says the same numbers in one line. `factory summary` writes one short message a day: what landed, what
waits for you, what is stuck, and where the page is.

## Glossary

| Term | Meaning |
|---|---|
| Main | The project's main branch on GitHub: the version everyone builds on, and staging. Settings, tests and lessons that judge a change are read from it. |
| Commit | One saved version of the project's files in git, named by its id; an exact version is one commit. |
| Pull request | A proposed change on GitHub, from a branch to main, that is checked and reviewed before it lands. One task is one pull request. |
| Land, landing | Merging an approved pull request into main. Only the checks machine lands, under the landing account. |
| Requirement | One thing the owner wants, written in the plan with a stable id (such as `R-1`) that tasks name and that is retired, never deleted. |
| Master PRD | The project's product document, written by the planning side in step 1b: its requirements, architecture and services. |
| Wave file | The file on main that lists one wave's tasks, each with its paths, size, undo line and the requirements it serves; the queue reads it. |
| Owner | The person who decides. Approves under a name in the settings, which is never an agent's account. |
| Planning side (primary) | The model family that plans, approves specs and reviews risky builds. |
| Building side (secondary) | The other model family, which writes specs, builds and checks. |
| The runner, the checks machine | The kit's two loops, with no model: the runner starts agents; the checks machine tests, lands, opens cards, releases and writes the page. |
| Card | A GitHub issue labelled `factory`: one task, from intake to done. |
| Wave | A set of tasks (`wave_size`, 5 by default) the owner approves together; the next is drafted when one closes. |
| Spec | The pull request before a build: the manifest, the contract and acceptance tests that fail until the work is done. |
| Task folder | `docs/tasks/<id>/` on main: a task's manifest (`task.json`) and its contract, landed by the spec. |
| Contract | The spec's plain description of what the build must do, beside the manifest; a risky task's contract fills three more sections. |
| Manifest | `task.json` in the spec: the files the build may change, the risk and the requirements served. |
| Acceptance test | A test written in the spec that must fail by running before the build and pass after it. |
| Hidden check | An acceptance check the planning side writes and the builder never sees. On wherever `hidden_checks_dir` is set: by set-up when the checks run on a cloud machine, unset on the owner's computer. `factory hidden sync` fills the folder, using two more settings ([SETTINGS.md](SETTINGS.md)). |
| Gate | The checks machine's grade of a change on its exact version, in a clean copy, after main has been tested alone. A project may have one gate per build tool (`gates`), each guarding its own folders. |
| Check, review, approval | A check is the building side's look, under the reviewer account; a review is the planning side's; an approval is only the owner's record. The reviewer account (`accounts.reviewer`) is a GitHub login: the building side's checks (of a spec, a build and a plan) and the planning side's spec reviews and risky-build reviews are all posted under it; the review job (`jobs.reviewer`) is the planning side's review of a risky build. The two share a word in the settings and are different things. |
| Exact version | The commit a verdict was given on. A new commit voids the verdict. |
| Record | One approval in the write-once store: item, exact version, value, who, when, and a signature when a key is set. |
| Risky | A card with a risk label, or a change touching a risky path from the settings. Risky work takes the planning side's review. |
| Profile | How a test runner is started and how its result is read (ran, did not run, failed, did not compile), written as a file: the kit ships some under `profiles/`, and a pack may add one. |
| Functional spec | A document in the business's own words, kept whole under `docs/plan/functional/`, that the requirements are cut from; it names no file, and `factory plan ids` gives each requirement its id. |
| Trace | For each requirement of a functional spec, the files in the code it touches, each with a line copied from it, or the words that nothing exists for it yet; kept in `docs/plan/trace.json` and checked by the plan check. |
| Pack | The team's own skills, servers, profiles, conventions, words and closed paths, kept on main under `.factory/packs/` and changed only by a change of its own that the owner approves ([PACKS.md](PACKS.md)). |
| Server recipe | A named way to start a server a test needs: how to start it, how to know it is ready, how to stop it and how long to wait; kept in a pack, named by a gate or by `agent_servers`, and run by the kit, never by an agent. |
| Ladder | What happens to a task that keeps failing: re-cut, the other family once, then parked. |
| Parked | Stopped with a plain choice for the owner while the rest goes on. |
| Wait | A pause that is not the task's fault (a usage limit, a lost sign-in or network, a red main); it uses no attempt. |
| Staging, `prod` | Main is staging and is verified after every landing; `prod` is the branch production runs, moved only forward on the owner's record. |
| Observe mode | How an adopted project starts: the factory reports and blocks nothing; the old process lands. |
| Cut-over | The checked list that hands landing from the old process to the factory. |
| Landing account | The one account that lands work: a landing-only account, or the owner's own login in practice mode. (The `lander` setting is different: it says which process lands, `old` or `factory`.) |
| Practice mode, real mode | Practice: agents run as the owner under a guard that stops common mistakes. Real: each agent runs in a container that holds no GitHub token and no approval folder, and of your sign-ins only its own model tool's (none when the owner chose API keys); or, by the owner's recorded choice read from main, agents run on this computer with the reach of the owner's account. |
| Relay | In real mode, the process on the runner that acts for an agent on GitHub, only for its own card and role, and, when the owner chose API keys (`sandbox.model_access: relay`), makes its model calls with the provider's key; the agent holds no GitHub token and no key. |
| Stage | Where a card is in the flow, shown by its one `stage/...` label on GitHub (intake, spec, build, gate, review, human, done). Not the same as staging. |
| Skills | One page of instructions per job (`skills/flow/`), installed into each model tool by `factory install --tool NAME`; each agent's prompt also carries its own role's skills, read from main. |
| Status page | The one page the owner reads: what waits for them first, computed from GitHub and main. |
| Lesson | One line in `.factory/lessons.md`, from a miss seen on two cards, read into matching prompts. |
| As-is report | The facts `factory adopt` records about a half-built project. |
| Go-ahead round | A test of the kit by fresh agents on one frozen commit, with each finding checked by a second agent. |

## Limits

Everything here is built and tested against an in-memory GitHub, real `git` and scripted stand-ins for the model
tools. None of it has yet met a real model tool, a real GitHub repository or a real cloud account; the page
[REAL-RUN.md](REAL-RUN.md) is the one list of what that first run must check. The other limits are said once, in [the
README's project status](../README.md#project-status).

## See also

- [The flow table](FLOW.md): each step and the tests behind it.
- [The runner's facts and stages](RUNNER.md): exactly what the runner reads from GitHub and what moves a card.
- [Settings](SETTINGS.md), [the checks machine](MACHINE.md), [the second model tool](CODEX.md).
- [The Master PRD](program/PRD.md): the agreed process, the rules and their reasons, and what is built.
