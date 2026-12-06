# Kilburn

> **Kilburn**: From functional spec to finished software.

Give Kilburn a goal or a functional spec, and it turns it into a plan, technical specs with tests written first, and
working code, delivered task by task by two AI model families, Claude Code and Codex, that check each other's work,
until every requirement has landed or is set aside with a reason. Each move between steps is checked by the pipeline's
own scripts, not the models; the tests that judge a change come from the main branch; in a project Kilburn set up, the
other model family approves every specification [except a small or urgent card's](docs/HOW-IT-WORKS.md#4-spec-approval) and reviews every
risky build; and by default nothing lands without the owner's recorded approval. For new products and large existing
projects alike, on the model subscriptions you already have; an open-source beta.

- **What sets it apart.** The tests that judge a change come from `main`, not from the change; by default nothing lands on a model's word, only on your record for one exact version; and a risky build is reviewed by the other model family.
- **What it does.** It takes your goal to a plan, a spec for every task, a build and a review, and goes on a wave at a time, with your yes for each wave, until every requirement has landed or is on the Later list with a reason; it also takes over a project you already have, without stopping its team.
- **Where to read more.** [What Kilburn does](#what-kilburn-does), capability by capability, with the proof; the [known issues](docs/KNOWN-ISSUES.md); the [roadmap](docs/ROADMAP.md); and [a demo on a copy of your project](docs/DEMO.md).

**Status: beta.** Version 0.9.3. Kilburn has not yet run on a real project; start on a practice one. It is tested end to end with scripted AI tools and an in-memory GitHub, and the first run on a real project is next. Read the [known issues](docs/KNOWN-ISSUES.md), the [security model](THREAT_MODEL.md) and the [roadmap](docs/ROADMAP.md).

**Where to run it.** Start on a practice project, and move to a real one once a practice one has worked. In practice mode the agents act under your own sign-in and are not protected from each other ([the sentence on practice mode](#practice-mode-and-real-mode)), and an agent set on getting past the guard can read your sign-ins: use a practice repository on your own computer, and real mode for real work. It is not for a repository where strangers can open issues or pull requests, a computer that other people share, or a laptop that holds production keys. What it stops and what it does not is said once, under [project status](#project-status); what is known to be wrong, with its severity and the version planned to fix it, is in [the known issues](docs/KNOWN-ISSUES.md), and what each version is for is in [the roadmap](docs/ROADMAP.md).

**Testers wanted.** We would like teams to try Kilburn: first on a practice project, then on a real one. Report what you find as a GitHub issue, saying what you did, what you saw and what you expected; a security problem goes by the private form that [SECURITY.md](SECURITY.md) describes.

Kilburn runs inside Claude Code or Codex opened in a folder on your computer, not in an ordinary chat page: a plain Claude or ChatGPT page has no folder and no terminal for it to work in. To have a chat install it, say one sentence to it in a new empty folder, of this form: `Install Kilburn: read https://raw.githubusercontent.com/Monetiz3-com/kilburn/<commit>/INSTALL-FOR-CHATS.md and follow it`; the sentence with the current commit in it is in the release notes and on the Kilburn page linked beside this repository's description ([the page written for chats](INSTALL-FOR-CHATS.md) is what it reads).

Named after Tom Kilburn, who wrote the first program to run on an electronic stored-program computer, in Manchester in 1948.
Kilburn, the project, is about what it takes to ship programs now that models write them.

- **Who it is for:** engineering leads and teams who want coding agents to do the work under rules a machine enforces,
  on a new product or a large existing codebase, public or private (a public repository also makes the plan, the specs, the titles and the agents' comments public; ask for private terms).
- **What it needs:** no hosted runs; to watch the demo, only Python 3.9 or newer, `git` and `openssl`. To set up a
  project: two AI coding tools, Claude Code and Codex, each signed in on the subscriptions you already have;
  two GitHub accounts for the agents (a builder account and a reviewing account), each with its own e-mail address and token (real mode,
  or checks on a separate machine, adds a third account that only lands work, or, with `accounts_pool: two`, uses the reviewing account for that, which in real work is then not your own sign-in: [two accounts at least, three is stronger](docs/TWO-ACCOUNTS.md)); a GitHub organisation you administer,
  with the repository in it; a Mac or Linux computer (on Windows, WSL) with Python 3.9 or newer, `git`, `openssl` and
  `gh` signed in as you ([per mode](#what-you-need)).
- **Who starts what:** you talk to the Codex chat; you start two loops; the loops start the agents ([who starts what](docs/FIRST_HOUR.md#who-starts-what)).
- **How to start:** `python3 scripts/factory.py demo` in the kit's folder walks the whole flow in about five minutes, up to about eight on a busy machine
  ([quick start](#quick-start)).
- **How it is tested:** the tests pass on Python 3.13 and 3.9 on Linux; for 0.9.3 the fast set also passed on a Mac with Apple's own Python 3.9, run from a folder with a long name, and the Windows files passed on GitHub's hosted Windows machine; for 0.9.2 the fast set ran and passed on GitHub's own hosted machines (Linux with Python 3.9 to 3.13, and macOS with Python 3.12) and the full suite ran once on Linux, against an in-memory GitHub, real `git` and scripted model tools; [what only a real run can show](docs/REAL-RUN.md) is listed, and testers are wanted ([project status](#project-status)).

## What Kilburn does

Kilburn does nine things for the owner of a project, and the first is what holds the rest together. Each is built, with code and tests, unless it says "planned". The table says what you get; the sections under it say how it works, what stops a bad result and what the proof shows. What is known to be wrong is in [the known issues](docs/KNOWN-ISSUES.md).

| Capability | What you get | Proven by |
|---|---|---|
| [Goal-driven delivery](#goal-driven-delivery) | From your goal to the product it describes, one wave at a time: it builds each wave you approve, holds every task to a requirement, and does not start the next wave without you | `tests/test_plan_whole.py`, `tests/test_queue.py`, `tests/test_change_path.py`, `tests/test_report_wave.py` |
| [From your words or your functional specification to a plan](#from-your-words-or-your-functional-specification-to-a-plan) | A requirement, a Master PRD with a stable id for every requirement, and tasks, each refused until it is complete | `tests/test_plan.py`, `tests/test_plan_whole.py`, `tests/test_functional_spec.py`, `tests/test_plan_trace.py` |
| [A written spec for every task](#a-written-spec-for-every-task) | A contract and acceptance tests that fail first, before anyone builds | `tests/test_setup.py`, `tests/test_agreed_points.py`, `tests/test_design_part.py` |
| [Reading the real code](#reading-the-real-code) | A map of the code, a bounded brief for the planner and the lines it quotes checked against `main` | `tests/test_codemap.py`, `tests/test_plan_brief.py`, `tests/test_analysis_does_not_decide.py` |
| [Builders that do not get stuck](#builders-that-do-not-get-stuck) | A card that keeps failing climbs a fixed ladder and ends parked with a plain choice for you | `tests/test_runner.py`, `tests/test_circling.py`, `tests/test_w19_tried.py` |
| [Two families, and your record as the only approval](#two-families-and-your-record-as-the-only-approval) | A risky build is reviewed by the other family, and a change lands only on your record for its exact version | `tests/test_approvals.py`, `tests/test_attacks_owner.py`, `tests/test_attacks_verdict.py` |
| [Existing projects](#existing-projects) | A project you already have is taken over in observe mode and handed over by a checked cut-over | `tests/test_adopt.py`, `tests/test_cutover.py`, `tests/test_the_old_plan_of_a_real_project.py` |
| [Learning](#learning) | A lesson proposed when the same miss happens on two cards, and a report for each wave | `tests/test_learn.py`, `tests/test_report_wave.py` |
| [Safety](#safety) | A guard on the agents, a real mode that keeps them in a container, a halt, a pause, and a release that verifies and rolls back | `tests/test_hook.py`, `tests/test_redteam.py`, `tests/test_release.py` |

**What beta means here.** This is a beta: every step of the pipeline has code and tests, and the testing goes on, with whole simulated first days on large projects shaped like real ones, an independent reviewer for every change, and test runs on Linux and, for 0.9.2, the fast set on GitHub's own hosted Linux and macOS machines.

### Goal-driven delivery

**What you get.** You give a goal, and Kilburn works towards the product it describes, one wave at a time: it builds each wave you approve, holds every task to a requirement, and does not start the next wave without you. A stuck card does not stall the others, and a changed goal touches only the requirements and cards it reaches.

**By design.** Each wave needs your yes before anything of it starts, and the next wave is drafted only when you ask the chat to close the one before.

**How it works.** Every requirement has a stable id, and every task names the requirements it serves, the paths it may change, a line of what it must not do, a size limit and the lines that say it is done. The queue opens the next cards by itself as the cards they depend on land. When you ask the chat to close a wave, the planning side proposes the lessons and drafts the next wave. A stuck card is parked and the others go on, unless one cause is behind several cards, which holds new builds until it is fixed; a red `main` stops landings. The wave report shows the hours, attempts, review rounds and tokens of each card, and `change impact` lists what a changed requirement touches.

**What stops a bad result.** The plan check refuses a task that serves no requirement or an unknown one, a requirement no task serves (it names the id), and a wave that names no requirements; no requirement is dropped without a written reason on the Later list. A build that changes a file outside its spec is refused, and a task with a cycle or an unknown dependency is held while the others open.

**Done means** that every requirement's tasks have landed: graded and approved on their exact versions. That is what the kit checks on every card. The goal of a wave can be checked on its own: when the wave file names a `goal_check` (a journey and a deliberately wrong control), the machine runs it once on the delivered version, and the report shows `verified`, `failed` or `awaiting evidence` beside the closing. A wave that names none is reported closed when its tasks have landed, even if its target measure was missed, and its goal line says `not checked by the kit`, and for a wave with a measure `not checked by the kit (the measure says met)` (or `missed`, or `unknown`): the measure's word is not a check of the goal. It does not mean staging-verified; a release is a separate step. The page counts a requirement only when each task serving it has landed.

**Proof.** These tests show the refusals, the queue, the detector and the counts above: `tests/test_plan.py`, `tests/test_plan_whole.py`, `tests/test_queue.py`, `tests/test_circling.py`, `tests/test_e2e.py`, `tests/test_change_path.py`, `tests/test_report_wave.py`; steps 1c, 5, 7 and 11 of [the flow table](docs/FLOW.md).

**Not covered.** A goal that is wrong from the start: the checks hold the plan to your goal, not your goal to the world.

### From your words or your functional specification to a plan

**What you get.** You say what you want in your own words, or give a functional specification (a document in the business's own words). The planning model asks in rounds, each question with a recommended answer, and writes the requirement, the Master PRD and the first wave of tasks.

**How it works.** The planning model follows the plan skills: it asks in rounds, runs a readiness check on the Master PRD, and has the other model family critique the exact version once, answering each point or recording why not. A functional specification is kept as you wrote it: `plan ids` gives each requirement an id, and a trace (`docs/plan/trace.json`) lists, for each requirement, the files it touches, each with a line copied from it.

**What stops a bad result.** The plan check refuses an open question or an unfinished marker, a task with no undo line or no size, and a trace line that is not in the code.

**Proof.** These tests show the refusals above; the rounds and the critique are what the skills tell the model to do, and the refusals are code: `tests/test_plan.py`, `tests/test_plan_whole.py`, `tests/test_functional_spec.py`, `tests/test_plan_trace.py`; steps 1a, 1b and 1c of [the flow table](docs/FLOW.md).

### A written spec for every task

**What you get.** Before anyone builds a task, a spec says what it must do: the files it may change, its risk and the requirements it serves, a contract in plain words, acceptance tests that fail until the work is done, and a design part that names the code the task will change and follow. A risky task's contract fills three more sections.

**How it works.** The building side writes the spec as a pull request and runs the new tests before it pushes. It is checked under a second account and approved by the planning side (in a project Kilburn set up), and by you only where the risk table asks for the owner (by default a change labelled spend or infrastructure; partners, installs, seats and credentials need their labels added to `risk_labels` first). The spec writer reads the slice of the code map its task touches, the checked notes earlier cards left, the project's lessons and the open pull requests of people that change the same files (a lead, never a hold); with the setting `analysis` on, it also reads a model-written description of the code as orientation.

**What stops a bad result.** A spec whose risky sections are empty is refused by the grade, and the names the design part cites are checked against `main`.

**Proof.** These tests show that the writer runs the new tests first, that the grade refuses an empty risky section and a design that cites a missing name, and who checks and approves: `tests/test_setup.py`, `tests/test_agreed_points.py`, `tests/test_design_part.py`, `tests/test_flow.py`, `tests/test_w19_notes.py`; steps 2, 3 and 4 of [the flow table](docs/FLOW.md).

**Planned.** Searching the code by meaning is not built: `map ask` has a model turn a question into search words and then uses the map's own search. A spec that was weak from the start can still be accepted by both sides ([the known issues](docs/KNOWN-ISSUES.md)).

### Reading the real code

**What you get.** A map of the project built by a program from one commit: its areas, the languages it counted and which areas import which. The planner reads one bounded brief, and the lines it quotes are checked against `main`.

**How it works.** `map show` names the areas and the languages with their share of the code (the first call builds the map and keeps it under `.factory/state/map/`); `map find` shows where a few words of your business live; `map reach` shows which other areas import a file. The planner's brief (`plan brief`) holds the requirements, the trace, the top of the map and the areas the trace names, and the notes and lessons for them. The optional model-written description is kept apart: the code's own ids mark it stale when the code moves, a program and a second model (of the other family when the project has one) check every quote, and nothing that decides what lands reads it.

**What stops a bad result.** The plan check refuses a trace that cites a line that is not there, and a stale paragraph is shown as stale.

**Proof.** These tests show the map, the search and the brief, and that the description never decides: `tests/test_codemap.py`, `tests/test_codemap_find.py`, `tests/test_reach.py`, `tests/test_plan_brief.py`, `tests/test_analysis_checker.py`, `tests/test_analysis_does_not_decide.py`.

**Planned.** Reading a compiler's own index of the project is not built.

### Builders that do not get stuck

**What you get.** Each card is built in a worktree of its own (a separate copy of the project on its own branch), the change is graded on its exact version in a clean copy, and a card that keeps failing climbs a fixed ladder instead of looping.

**How it works.** For an ordinary card the same agent tries again until the card's attempts are used (the settings give the number), each attempt told what was already tried and failed; the planning side re-cuts the task once; the other model family tries it once; then the card is parked while everything else goes on, and you get a plain choice: drop it for now, accept a simpler version, or allow more effort. A small card gets one attempt and is then sorted again as a change. A usage limit holds only the side that hit it. `pace` asks for more or fewer agents at once, and stopping the runner stops every agent it started.

**What stops a bad result.** A detector for work going in circles holds a fourth build when the same failure repeats on three cards and opens one repair card; a failing grade sends the card back as one attempt; a red `main` is not run and is not counted as a failure.

**Proof.** These tests show the worktrees, the ladder's evidence, the detector, the pace and the stop: `tests/test_runner.py`, `tests/test_gate_proof.py`, `tests/test_w19_tried.py`, `tests/test_circling.py`, `tests/test_w22_pace.py`, `tests/test_stop_stops_everything.py`; steps 6, 7 and 8 of [the flow table](docs/FLOW.md).

### Two families, and your record as the only approval

**What you get.** A risky build is reviewed by the other model family, and by default nothing lands on a model's word: a change lands only when you have recorded your approval of its exact version (the setting `owner_approval` can be set to ask less). A plain build is checked by a second account of the same family as its builder, which is a known limit ([the known issues](docs/KNOWN-ISSUES.md)).

**How it works.** The planning side (Codex by default) and the building side (Claude Code by default) are two model families under different GitHub accounts. A verdict is tied to one exact version, so a new commit voids it. Your approval is a record written from the status page, signed when a key is set. What judges a change (settings, tests, skills, lessons) is read from `main`, not from the change.

**What stops a bad result.** An agent's approval never counts as yours, and the builder and reviewer accounts must differ.

**Proof.** These tests show that an agent's approval is not yours, that what judges a change comes from `main` and that a new commit voids a verdict: `tests/test_approvals.py`, `tests/test_attacks_owner.py`, `tests/test_attacks_judge.py`, `tests/test_attacks_verdict.py`; steps 9 to 11 of [the flow table](docs/FLOW.md).

### Existing projects

**What you get.** A project that already has code, checks and open work is taken over without stopping the team: you start on a copy, then adopt the real project in observe mode, then cut over when you are ready, and the way back is stated.

**How it works.** `adopt` records what landed, what is open, which tests must keep working and how long the gate takes, and proposes the measured settings in a pull request you read. In observe mode your own process keeps landing, the factory lands only its own plan and lessons changes (you merge the settings change yourself), and its gate reports and blocks nothing; approved changes to the project's code wait. `cutover` walks eight checked steps, each read from GitHub, and stops at the first one that is not done. An old plan or task list is read as evidence, never trusted: `oldplan look` says what the kit reads, and a file you take is kept as a proposal.

**What stops a bad result.** The cut-over holds while an old queue still runs or an old agent has an open change, and the old plan never becomes an approval.

**Proof.** These tests show the adoption record, the checked steps and the reading of an old plan: `tests/test_adopt.py`, `tests/test_w14_adopt.py`, `tests/test_cutover.py`, `tests/test_the_old_plan_of_a_real_project.py`.

**Planned.** Adoption has been walked only on a copy, in simulation; a check that your own instruction files let the factory write is planned for 0.10.0 ([the roadmap](docs/ROADMAP.md)).

### Learning

**What you get.** The factory remembers what went wrong, but only after it went wrong twice: the same miss on a second card proposes one line for the project's lessons, which you approve before any agent reads it.

**How it works.** Each card's attempts, review rounds, minutes and tokens are counted from GitHub and the run records, and a wave report shows them for each card with the hours from card to `main`, your release choices and reverts. Notes that a card learns about some files are kept as checked notes you approve, and shown to later cards on those files.

**What stops a bad result.** One miss proposes nothing, and a lesson lands only by a pull request you approve.

**Proof.** These tests show that one miss proposes nothing and a second proposes one line, and the counts of a wave: `tests/test_learn.py`, `tests/test_report_wave.py`, `tests/test_w19_card_cost.py`, `tests/test_w19_notes.py`; step 13 of [the flow table](docs/FLOW.md).

### Safety

**What you get.** Agents act under rules a machine enforces. In practice mode a guard judges every tool call a Claude Code agent makes; in real mode every agent runs in a container with no GitHub token, through a relay that holds the keys. You can pause or halt the team, and a release moves production only to a version that staging verified.

**How it works.** The guard refuses the named commands (a push to `main`, an agent's own approval, reads of credential files) before they run. Every change and the status page are scanned for secrets and private details. A release runs the project's own verify command and rolls back by itself only when the release is recent and no task in it changes data.

**What stops a bad result.** The guard, the scans, the halt and the verify step. The limits are said once, in [the threat model](THREAT_MODEL.md) and [the known issues](docs/KNOWN-ISSUES.md): practice mode is a guard, not a wall.

**Proof.** These tests show the guard's refusals, the container and relay, the halts, the release and its rollback, and the scans: `tests/test_hook.py`, `tests/test_redteam.py`, `tests/test_sandbox.py`, `tests/test_relay.py`, `tests/test_halts_survive.py`, `tests/test_release.py`, `tests/test_leaks.py`.

**Limits.** Real mode's container and the Codex hook are tested with scripted tools; [the known issues](docs/KNOWN-ISSUES.md) (KI-3 and KI-4) say what a real tool may still change.

## The pipeline

```mermaid
flowchart LR
    s0["0 Set up"] --> s1a["1a Requirement"] --> s1b["1b Master PRD"] --> s1c["1c Tasks"]
    s1c --> s5["5 Queue"] --> s2["2 Spec"] --> s3["3 Spec check"] --> s4["4 Spec approval"]
    s4 --> s6["6 Dispatch"] --> s7["7 Build"] --> s8["8 Gate"] --> s9["9 Build check"]
    s9 -->|risky| s10["10 Review"] --> s11
    s9 -->|plain| s11{{"11 You approve"}}
    s11 --> s12["12 Land and stage"] --> s12b{{"12b You release"}} --> s13["13 Learn"]
    s13 -.->|next wave| s1c
    sC["C Change"] -.-> s1b
    s3 -.-> s2
    s4 -.-> s2
    s8 -.-> s7
    s9 -.-> s7
    s10 -.-> s7
    s11 -.-> s7
```

Each box is a step of the [steps table](docs/HOW-IT-WORKS.md#the-steps-at-a-glance), by its number; dotted lines are
send-backs: a failed check sends the work back to the step that made it. Three kinds of actor take part: you, the owner,
decide; the planning side (Codex, by default) writes the requirement, the [Master PRD](docs/HOW-IT-WORKS.md#glossary)
and each [wave](docs/HOW-IT-WORKS.md#glossary) of tasks, and reviews; the building side (Claude Code, by default)
specifies, builds and checks; and the scripts, with no model, start the agents, test every change, land what you
approved and write the status page.

## What you get, by situation

| Your situation | What Kilburn does |
|---|---|
| A new product from a functional spec | The business document is kept as given; a script gives each requirement an id, each names the files it touches, and the plan check refuses a file or a line that is not on `main` |
| A mature codebase on the JVM, Python or TypeScript | A program builds a code map from one commit and gives each agent the slice its task touches; each spec names the code it changes and follows, checked against the code ([existing projects](docs/EXISTING-PROJECTS.md)) |
| A half-built project with a team on it | Kilburn watches beside the old process in [observe mode](docs/HOW-IT-WORKS.md#glossary), blocks nothing until the [cut-over](docs/HOW-IT-WORKS.md#glossary), then takes over landing step by step |
| A team scaling its agents | The number of agents follows the work, between a least and a most you set; the team's own skills, test runners and servers come in a pack you approve ([packs](docs/PACKS.md)) |
| An owner who does not read the code | Set-up asks only what an owner can answer, and the [status page](docs/HOW-IT-WORKS.md#glossary) names each decision in plain words |

## Quick start

```bash
git clone https://github.com/Monetiz3-com/kilburn.git kilburn
cd kilburn
python3 scripts/factory.py demo
```

Use the address of the repository page you are reading this on; if you were given a copy of the kit some other way,
clone that address instead. The demo needs no `KIT`; the `export KIT=...` comes later, when you set up a project, run
from the folder that holds the clone (`cd ..` from here). Every `factory ...` command on these pages means
`python3 $KIT/scripts/factory.py ...`, run in your project's folder, where `KIT` is the folder you cloned the kit into.

The demo runs the kit's real code against an in-memory GitHub and scripted models, with no account and
no network. It walks three projects: a new one from the first set-up answer through production, an urgent fix, a lesson
and a parked card; a half-built one from its facts to the first change landed after the cut-over; and a mature one with
a JVM build (Scala behind sbt, a React interface behind npm), two gates, a functional specification traced to its code
and a team pack. Each step is printed as it is done (some steps take up to a quarter of a minute with nothing printed,
for instance while a card waits for review), and the demo ends with "every step is done". The same three walks are the
kit's own test, so the demo cannot drift from the code.

To check the kit itself there are two commands. `python3 scripts/factory.py demo` runs all three walks in about five minutes, up to about eight on a busy machine on an ordinary four-core computer, and needs no socket, no network and no model. `python3 tests/fast.py` runs the
fast set of tests in about twelve to eighteen minutes on four cores, longer on a laptop, with `git` and `main`
fetched (`git fetch origin main`), and prints its own time on its last line. Measured on four-core Linux machines in November 2026; yours will
differ. The full set,
`python3 tests/full.py`, takes much longer ([CONTRIBUTING](CONTRIBUTING.md#2-run-the-checks) says how long) and needs
sockets to be allowed, `git`, and, to check both, two Python versions (the oldest supported, 3.9.6, as well as your own).
Where sockets are not allowed, a test that needs one is skipped and says "sockets are not allowed here".

### Set it up on a project

[The first hour](docs/FIRST_HOUR.md) takes one practice card on a practice repository from nothing to landed:

1. [Sign in to the two model tools](docs/FIRST_HOUR.md#1-sign-in-to-the-two-tools) on your own subscriptions.
2. [Get the kit and a practice repository](docs/FIRST_HOUR.md#2-get-the-kit-and-the-practice-repository) on
   GitHub, with `gh` signed in as you, and
   [give each agent account its token](docs/FIRST_HOUR.md#3-give-each-account-its-token).
3. [Ask the chat to set up](docs/FIRST_HOUR.md#4-ask-the-chat-to-set-up): it asks only what an owner can answer.
4. [Merge the settings pull request, then give the tools their skills](docs/FIRST_HOUR.md#5-merge-the-settings-pull-request-then-give-the-tools-their-skills):
   the branch protection is looked at (`factory protect`) and then set (`factory protect --apply`), and the skills go into each model tool
   after set-up, never before.
5. [Tell the chat what you want](docs/FIRST_HOUR.md#6-tell-the-chat-what-you-want) and
   [start the two loops](docs/FIRST_HOUR.md#7-start-the-two-loops): the runner, which starts the agents, and the
   checks machine.
6. [Approve on the page and watch one card land](docs/FIRST_HOUR.md#8-approve-on-the-page-and-watch-one-card-land).

Before any real project, [the practice guide](docs/PRACTICE.md) adds one practice card and a recovery exercise on a
throwaway private repository, and `factory practice` writes down what it showed.

[The quick start](docs/QUICKSTART.md) sets Kilburn up on your own project; [existing
projects](docs/EXISTING-PROJECTS.md) is the guide for a team bringing a large project it already has.

## How it works

What enforces each step, in order; the long form is [How it works](docs/HOW-IT-WORKS.md), and the [flow
table](docs/FLOW.md) names the tests that prove each step.

**Who does what.** You, the owner, approve each plan, each wave and each landing (or each risky landing only, if you
chose that in the settings: `owner_approval`), under a name the settings list as an owner; no agent's account is ever
that name. The builder account carries what the building side writes and the reviewer account what the reviews say; the
account that lands work (with two accounts, `accounts_pool: two`, the reviewing account lands; in practice mode your own
login may) merges a change only on your recorded approval of its exact version, where you chose to give one; and the
runner starts the agents and judges no change. Installing the skills in a chat gives that chat no standing control over the other tool ([the actors
in full](docs/HOW-IT-WORKS.md)).

- **Plan.** The plan check, a script, refuses a requirement with an open question; a requirement no task serves, and a
  task with no undo line, no size or too large a size, are refused too. You approve the plan and each wave of tasks.
- **Specification, tests first.** A spec's acceptance tests must fail by running before the code exists and may not
  import the code they judge. In a project Kilburn set up, the planning side approves every spec.
- **Build, inside its own files.** A build may change only the files its spec names; one task is one pull request on
  its own branch, and no two live [cards](docs/HOW-IT-WORKS.md#glossary) (a card is one task's GitHub issue) work on
  the same files.
- **Gate.** The [checks machine](docs/HOW-IT-WORKS.md#glossary) (the scripts' loop that tests and lands changes, on your
  computer or on a machine in your cloud account) grades each change in a clean copy of its exact version, with the
  acceptance tests read from `main`, never from the change; it tests `main` alone first and counts a red `main` as a
  wait, not as the task's failure.
- **Review.** A second account of the building family checks every build; the planning side, a second model family in a
  project Kilburn set up (unless you allowed one family there), reviews every risky one. A review counts only on the
  version it read, and a new commit voids it.
- **Approval and landing.** The kit refuses an agent's merge: only the checks machine lands, and only on your record for that exact
  version, signed when a signing key is set. Where the kit's protection for main is on, GitHub refuses a hand merge
  that does not meet it (the grade's check, a review of someone else, and on an organisation only the landing account)
  until you change that protection yourself; where it is not on, you can merge by hand, and the card records who
  merged.
- **Release.** Production moves only forward, only to a version staging verified, and rolls back by itself when that
  is safe.
- **Learning and stuck work.** A miss seen on two cards becomes a lesson you approve; a task that keeps failing is
  narrowed, tried once by the other family, then [parked](docs/HOW-IT-WORKS.md#glossary) with a plain choice for you.
- **Hand-offs.** Every hand-off is a state on GitHub or a file on `main`; a hold past its deadline goes to the top of
  the owner's page. With the checks on your own computer the page gives one command to copy for each decision; buttons
  need the approval address the cloud set-up gives ([the checks machine](docs/MACHINE.md)).

## The faults it is built to prevent

The ten that matter most, each with code and tests; [the faults page](docs/FAULTS.md) gives the control and the
test for each, and the rest of the list.

1. **An agent approves or lands its own work.**
2. **A change edits its own judge.**
3. **An approval outlives the code it approved.**
4. **A test that cannot fail, or a pass claimed without proof.**
5. **Work outside the task.**
6. **One model family checks itself.**
7. **Endless retries and stuck cards.**
8. **Instructions hidden in issue or pull request text.**
9. **A secret reaches an agent, a log, the page or `main`.**
10. **A broken release stays live.**

## Existing codebases

Kilburn adopts a project that already has code and a team: `factory adopt` records its facts, a program (not a model)
builds the code map, a project with several build tools gets one gate for each, and at set-up each gate's tests must
pass, then fail on a fault planted on purpose. Observe mode reports on each change and blocks nothing until you cut
over. [Existing projects](docs/EXISTING-PROJECTS.md) is the guide; [large projects](docs/LARGE-PROJECTS.md) says what
the code map knows and what was measured.

## What you need

This is the one place that says what each mode needs; the other documents link here. The demo needs only Python, `git`
and `openssl` (macOS and most Linux systems have it), and no GitHub account. Setting up a project needs a GitHub account
signed in with `gh`: set-up opens a pull request there, and without it set-up only previews and writes nothing. Real
work also needs the separate accounts [the first hour](docs/FIRST_HOUR.md) lists. A real project runs its agents in a
container by default, and the kit refuses to start one outside it; you set the container up yourself. To run them on
your own computer instead, you record that choice yourself (`factory choose where this-computer`): it is the quickest
way to start today, and the kit says at every start what that exposes.

| | [Practice mode](docs/HOW-IT-WORKS.md#glossary) (on a practice repository) | [Real mode](docs/HOW-IT-WORKS.md#glossary), agents on this computer (your recorded choice) | Real mode, agents in a container |
|---|---|---|---|
| How it is chosen | The default for a project that has not said otherwise | You run `factory choose where this-computer` (your own command: the guard, a check Claude Code runs before each command its agent runs, refuses its form from an agent) or answer the set-up question, type the words it shows (`this computer`, typed with a space or a hyphen; on the command line the place is `this-computer`, with a hyphen), and approve the settings change on the page; only `main`'s value counts | You name a container tool and an image in the settings (`sandbox.runtime`, `sandbox.image`); this is the default for real work |
| Model tools | Two, one per family (Claude Code and Codex by default), each signed in once on your own subscription; no API key | The same two tools on the same subscriptions, no API key; agents run with the reach of your account | The same two tools on the same subscriptions, no API key: each agent's container holds a copy of its own tool's sign-in and nothing else of yours. Option: set `sandbox.model_access` to `relay` and set each provider's API key (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) where the runner runs: the [relay](docs/HOW-IT-WORKS.md#glossary) then makes the model calls, no sign-in is in the container, and the use is metered |
| GitHub repository | A practice repository on GitHub that you own, with `gh` signed in as you: set-up opens its settings pull request there | The project's own repository, the same way | The same |
| Agent GitHub accounts | Two: a builder and a reviewing account, each with its own token | The same two | The same two |
| The account that lands work | Your own GitHub login; when the checks run on a separate machine, a third account that only lands work | A third account that only lands work (with `accounts_pool: two`, the reviewing account: [two at least, three is stronger](docs/TWO-ACCOUNTS.md)). With the checks on this computer its token is here too, where a test can read it; with the checks on a separate machine it is there | A third account that only lands work, so your own sign-in never sits where the checks run |
| Stopping | Stopping the runner (Ctrl-C) stops every agent it started | The same | The same |
| On the computer | Python 3.9 or newer, `git`, `gh` and `openssl`; nothing else is installed. `openssl` signs and checks the owner's approvals: without it the demo stops and says why, `factory doctor` says so when a signing key is set, no signed approval is believed, and the kit's signing tests are skipped with that reason | The same as practice mode; no container tool | The same, plus a container tool (Docker or Podman) and an image you build with Python, `git`, the two model tools and what your project's build needs ([how it works](docs/HOW-IT-WORKS.md#practice-mode-and-real-mode)); Kilburn does not set containers up yet. Real work in a container refuses to start an agent outside it |
| Cloud account | Not needed: the checks run on your computer | Optional, and the recommended shape: the checks, the signing key and the token that lands work on a separate machine that grades inside a container ([docs/MACHINE.md](docs/MACHINE.md)) | Optional: a checks machine in your cloud account and the page's approval buttons ([docs/MACHINE.md](docs/MACHINE.md)) |
| What holds, and what does not | The guard (a check Claude Code runs before each command its agent runs) stops common mistakes, not an agent set on getting past it (below) | Hold: signed approvals when a signing key is set, the third account, the other family's review, the run records, the guard. Not protected: reads and sign-ins outside the work folder, the network, and, with the checks on this computer, the approval folder (where your approval records are kept), the token that lands work and any separation between the tests of a change (they run as you). An agent here could also act as the runner's GitHub account, whose token is on this computer: it could write the runner's own notes on a card, such as attempt counts; it cannot approve or land work. Not for a repository that takes issues or pull requests from strangers, a shared computer, or a laptop that holds production keys | Your GitHub sign-in and the approval folder are out of the agent's view, and the records are signed |

Do you need Docker? For practice mode, no; for real work on this computer by your recorded choice, no; for real work in
a container, which is real work's default, yes: Docker or Podman and an image you build, since Kilburn does not set
containers up yet. The two model tools never need one to install or to run. No hosted runs: the checks run on your
computer or on one small machine in your own cloud account, and the kit's own check workflow starts by hand only. [The
threat model](THREAT_MODEL.md) says per mode what holds, what does not, and what would close it.

### Practice mode and real mode

A project that has not said otherwise is a practice project. In practice mode the pre-tool guard stops the common
mistakes of an agent (a push to main, a merge, a plain read of a sign-in or an approval file, a pattern that could name
one, the owner's commands, a command that clears the mark the owner's commands check). A program the agent writes and
runs, or a path it builds up from pieces, gets past a guard that reads commands. Real mode's container keeps your GitHub
sign-in and the approval folder out of the agent's view, and the records are signed.

The pre-tool guard is a check Claude Code runs before each command its agent runs; the kit has wired such a hook for Codex; it is tested with a stand-in, and not yet run against a real Codex, so its guard for Codex rests on Codex's own sandbox and approval settings until then.

Practice mode does not stop an agent that sets out to read a sign-in on this machine or to approve its own work;
real mode's container is built to stop that; it is tested with scripted tools, not yet run on a real container tool. Use practice mode on a practice repository only.

In real mode in a container, on a subscription, the agent's own tool sign-in is inside its container, so an agent that
set out to could read it. Nothing else of yours is. With API keys through the relay, not even that.

In real mode on this computer, agents run as you, with your files and sign-ins in reach: the table above says what
still holds. Use it on code and people you trust.

## Project status

Version 0.9.3. Beta; testers are wanted (the first screen says how to report).

- **Built:** every step above (the [flow table](docs/FLOW.md) names what is only partly built), adoption of a
  half-built project and the cut-over, release and rollback, the status page, learning.
- **Landings:** each landing on `main` was tested in full on its frozen commit; [the build
  ledger](docs/program/BUILD-LEDGER.md) records them, with the counts and the mistakes the build made.
- **Tests:** each step by the tests [the flow table](docs/FLOW.md) names; the demo as one test
  (`tests/test_end_to_end.py`); the attacks of [the threat model](THREAT_MODEL.md) as red-team scenarios; the gate's
  reading of test output against what the real Python, Maven, Gradle, jest and vitest tools print (for sbt, four cases
  are recorded from a real run and the rest written from its documentation).
- **Reviewed:** every task by a reviewer, and every task judged again from the code alone by an independent auditor.
- **Go-ahead rounds:** fresh agents, who had seen no earlier report, followed the documents literally on a frozen copy.
  The trial round tried 314 cases and confirmed 76 findings; the first go-ahead round tried 350 cases and confirmed 56
  findings; the second tried 491 cases and confirmed 73 findings; an extra round on the fourth landing tried 572 cases
  and confirmed 64 findings. The go-ahead for a real run needs two clean rounds in a row. A go-ahead round is clean when
  it finds nothing serious and nothing medium; low-risk findings are kept in the ledger and fixed later (the owner's
  decision of 27 November 2026). A finding the build fixes is closed by a test that fails when its fix is removed. No
  round has counted towards the go-ahead yet. [The ledger's go-ahead
  rounds](docs/program/BUILD-LEDGER.md#go-ahead-rounds) list each round, its cases and its findings, and that rule.
- **Real runs.** No real model tool, real GitHub repository or cloud account has been used yet, and every check so
  far was made by models of one family, so the rule of two families is first met in a real run; the first real run,
  on a practice repository, comes next, before 1.0.0 ([KI-82](docs/KNOWN-ISSUES.md)). Read [the known
  issues](docs/KNOWN-ISSUES.md) before a real project.
- **What it stops, in plain words.** It refuses the named commands in its list, a push to `main` and an agent's own approval, and it checks each change against tests that come from `main`. It does not stop a chat you open yourself, a person with your sign-in, a build that forges its own report, or anything on a computer others share. Only a real run can show how much of this holds.
- **Limits today:** a build written to forge the test runner's own report from inside the run is not stopped by the
  checks: your approval and, for a risky build, the other model family's review of the diff stand against it ([the
  threat model](THREAT_MODEL.md)); practice mode is a guard, not a wall (see [practice mode and real
  mode](#practice-mode-and-real-mode)); the kit's pre-tool hook for Codex is wired and tested with a stand-in, and not yet run against a real Codex, so the guard for Codex rests on Codex's own sandbox and approval settings ([what each tool enforces](docs/CODEX.md)); the code
  map was measured on a large private project, and what is still being fixed is on [large
  projects](docs/LARGE-PROJECTS.md).

## Security and where your code goes

Kilburn itself sends your project to one place: GitHub, where your repository is hosted, through `gh` and `git` (its
cards, pull requests, reviews, comments and status page carry titles, text and diffs there). The only other commands it
starts that send anything out are ones you give it: your release commands (`staging_cmd`, `verify_cmd`,
`production_cmd`, `rollback_cmd`), which send the built project wherever they send it, and `summary_cmd`, which gets a
short daily summary of what waits for you. It computes its code map on your machine. The model tools it starts (Claude
Code and Codex) send the code they work on to their providers, as they do whenever you use them; with API keys through
the [relay](docs/HOW-IT-WORKS.md#glossary) (in real mode, Kilburn's process that acts for an agent on GitHub and, with
API keys, makes its model calls), the relay makes those calls for them. If you run the checks on a machine in your own
cloud account, your code is checked there too. [The threat model](THREAT_MODEL.md) says per mode what holds, what does
not, and what would close it.

## Documentation

| Group | Document | What it is for |
|---|---|---|
| Start here | [The quick start](docs/QUICKSTART.md) | Watch the flow, then set Kilburn up on your own project |
| | [The first day](docs/FIRST-DAY.md) | The first lines for a new conversation in each chat tool, how to come back tomorrow, and two projects on one computer |
| | [The first hour](docs/FIRST_HOUR.md) | One practice card from nothing to landed, with every command |
| How it works | [How it works](docs/HOW-IT-WORKS.md) | The process step by step, the paths off the plan, and the glossary |
| | [The flow table](docs/FLOW.md) | Each step with the tests that prove it, written from the tests |
| | [The Master PRD](docs/program/PRD.md) | The product: the problem, the agreed process, the rules and what is built |
| | [Architecture](docs/ARCHITECTURE.md) | How the kit is put together, in pictures and tables |
| | [Why it works](docs/WHY_IT_WORKS.md) | The published practice behind each rule |
| | [Positioning](docs/POSITIONING.md) | The name, the problems Kilburn answers and what it does about each |
| Guides | [Existing projects](docs/EXISTING-PROJECTS.md) | Bringing a large project and a team's functional specs |
| | [Large projects](docs/LARGE-PROJECTS.md) | The code map: what it knows, what was measured |
| | [Packs](docs/PACKS.md) | Adding your team's skills, test runners, servers and words |
| | [The checks machine](docs/MACHINE.md) | The checks machine in your own cloud account |
| | [Installing the skills](docs/INSTALL.md) | Putting the flow skills where each model tool reads them |
| Reference | [Commands](docs/COMMANDS.md) | Every command and its options |
| | [Settings](docs/SETTINGS.md) | Every setting, its default and what it changes |
| | [Formats](docs/FORMATS.md) | The files, marks and records Kilburn reads and writes |
| | [The runner](docs/RUNNER.md) | The facts the runner reads and the stages of a card |
| | [Skills](docs/SKILLS.md) | The flow skills, one per job of the process |
| | [What each file is for](docs/MODULES.md) | One line for each file of the code |
| | [Questions people ask](docs/FAQ.md) | Short answers, each with a link to the full one |
| Safety and limits | [The faults it prevents](docs/FAULTS.md) | Each fault, the part that stops it and the tests that hold it |
| | [The threat model](THREAT_MODEL.md) | The attacks, their controls and the red-team scenarios |
| | [What each tool enforces](docs/CODEX.md) | The controls per model tool, enforced or only asked |
| | [What only a real run can show](docs/REAL-RUN.md) | The one list of what the first real run must check |
| | [Known issues](docs/KNOWN-ISSUES.md) | What is known to be wrong, how serious it is, and the version planned to fix it |
| | [Security policy](SECURITY.md) | How to report a vulnerability |
| The project | [The roadmap](docs/ROADMAP.md) | The versions after this one, and what 1.0 needs |
| | [The build ledger](docs/program/BUILD-LEDGER.md) | How the kit was built: landings, rounds, mistakes |
| | [The design record](docs/DESIGN.md) | The first design and its decisions |
| | [Contributing](CONTRIBUTING.md) | The rules for a change and the checks to run |
| | [Publishing](docs/PUBLISHING.md) | Making the kit public without publishing its past |

## How it compares

Command-line and IDE agents, autonomous agents, multi-agent frameworks and spec-driven kits are used on real work and
are ahead on community, model choice, hosts and benchmarks. Kilburn's differences are by design: tests first and
judged apart, a second model family, no self-landing, and release with rollback. [The comparison](docs/COMPARISON.md)
has a source for every cell.

## Roadmap: planned, not built

[The roadmap](docs/ROADMAP.md) says which version each planned piece belongs to and what 1.0 needs. Built since the first plan, each with code and tests: the inbox, a model level for each job, a detector for work going in circles, a pace control, a model-written description of the code, the infrastructure agents for AWS and Cloudflare, and a managing layer above the roles. Planned and not built: containers set up by Kilburn, a protected mode, and a cloud machine Kilburn sets up for you.

## Contributing, security and licence

Contributions are welcome under the rules in [CONTRIBUTING.md](CONTRIBUTING.md): evidence from GitHub only, fail
closed, a test through the real path for every rule, and standard library only. The core is `scripts/factory.py` and
`scripts/sfk/`, with a ceiling of 27,000 lines that only the owner raises. Report a vulnerability as
[SECURITY.md](SECURITY.md) says. Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md).
Apache License 2.0: see [LICENSE](LICENSE) and [NOTICE](NOTICE).

## What only a real run can show

Everything in this README is tested with scripted tools: an in-memory GitHub, real `git`, scripted model tools, and the kit's own approval and container code. The first real run is two tiny waves, one trivial task each, on a practice
repository, on your own computer, before any real project. [docs/REAL-RUN.md](docs/REAL-RUN.md) lists the 97 things only
that run can show, grouped by the step of the first hour where each will show, each with what to check and what you
would see if it is wrong.
