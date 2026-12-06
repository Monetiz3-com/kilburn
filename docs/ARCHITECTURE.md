# Architecture

> **Kilburn**: From functional spec to finished software.

This page gets you how Kilburn is put together, in pictures and the tables behind them, for an engineer or a maintainer.
For what each file does, see [MODULES.md](MODULES.md). For each command, [COMMANDS.md](COMMANDS.md); for each file and
mark it reads or writes, [FORMATS.md](FORMATS.md).

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

`tests/test_architecture_doc.py` holds this page to the code: the parts it names exist, the sides and accounts come
from `ROLES`, the local files are the ones the kit ignores, and each arrow of the card's picture is made by a real
card in a test.

## The idea in four lines

1. Two loops do the work: the **runner** (the command `run`) moves cards and starts agents; the **checks machine**
   (the command `machine`) tests, lands, releases and reports. In a project set-up made, neither does the other's job.
   Terms are defined in [the glossary](HOW-IT-WORKS.md#glossary); both together are "the scripts".
2. Two model sides take the roles: the **secondary** side writes and builds, the **primary** side approves and reviews.
3. Every hand-off is a state anyone can read on **GitHub** or on **`main`**. No step depends on a chat message or on a
   file on one computer.
4. An agent can be wrong, lazy or hostile, so what it says is never evidence. Only results from GitHub, the checks machine's
   own checks and the owner's records count.

## The parts

```mermaid
flowchart LR
  Owner([Owner]) -->|presses a button| Records[(Approval records)]
  Owner -->|merges settings and plan| Main[(main)]

  subgraph Computer["The owner's computer"]
    Runner["Runner<br/>runner.py, flow.py"]
    Guard["Guard<br/>hook.py, classifier.py"]
    Box["Container (real mode)<br/>sandbox.py"]
    Relay["Relay<br/>relay.py"]
    Agents["Agents<br/>primary and secondary side<br/>agents.py, adapters.py"]
  end

  subgraph Checks["The checks machine"]
    Machine["Machine pass<br/>mergejob.py, machine.py"]
    Release["Release<br/>release.py"]
  end

  GitHub[(GitHub<br/>cards, pull requests,<br/>reviews, statuses)]
  Page["Page<br/>page.py"]

  Runner -->|reads and writes cards| GitHub
  Runner -->|starts one agent per card| Agents
  Agents -->|every tool call| Guard
  Agents -.->|in a container| Box
  Box -->|no token: a socket| Relay
  Agents -->|push, pull request, review| Relay
  Relay -->|as the card and role the runner stamped| GitHub
  Machine -->|grades each head, lands, posts statuses| GitHub
  Machine -->|reads| Records
  Machine -->|lands| Main
  Machine --> Release
  Machine --> Page
  Runner --> Page
  Page -->|issue and page.json| GitHub
  Owner -->|reads| Page
```

The two boxes with a computer's name need not be one computer: by default the checks machine pass runs on the owner's
computer too (`checks_on: runner`), and the page says when either loop has gone quiet. The checks can instead run on a
small machine in the owner's own cloud account ([MACHINE.md](MACHINE.md)).

## The two loops

| | The runner | The checks machine pass |
|---|---|---|
| Command | `factory run` | `factory machine --once` or `--loop` |
| Started by | the owner, on their computer | the owner, on their computer or a machine in their cloud account |
| Runs agents? | yes, at most one per card, within the budget | never |
| Acts as | the runner's account; each agent as its role's account | the landing account only |
| Each pass | reads every card; decides what it waits for; moves it on; starts an agent when a role is due | fetches; tests `main` once per version; grades each open change on its exact head in a clean copy; lands what is approved; opens the next cards; stages and releases; refreshes the page |
| Writes | the card's labels and state comment, `Factory ...` comments, `factory/scan` and `factory/test` when `checks_on` is `runner` (in `merge_mode: job` its `factory/test` is `success` with "graded by the merge job", with nothing run: the grade is `factory/grader`), its heartbeat | statuses (`factory/grader`, `factory/review`, `factory/merge`, `factory/main`, `factory/staging`, `factory/production`), the landing itself, its heartbeat |
| Stops when | the owner stops it, or the team is halted (no agent starts) | the owner stops it, or after `machine_idle_minutes` of quiet with `--loop`; a halt of its own stops landing |
| Holds one lock | `.factory/runner.lock`: one runner at a time | the landing lock: passes never overlap |

The runner's cards run in threads, and the kit's git commands take turns in a project's one copy: by a thread lock inside a
process, and across the runner, the checks machine and a person's command by a lock file in the project's git folder
(`factory-git.lock`). Two at once would fail on git's own locks. An agent's own long run, in its own working copy, stays
parallel. Neither loop keeps a card's state in memory. A pass starts from what GitHub shows. The checks machine, switched off
in the middle of a pass, resumes without grading anything twice. The runner records an attempt before it starts an
agent, so a run that was cut off counts as one attempt and the next attempt starts the agent again.

## The two paths for checks

The gate on each change (`factory/scan` for secrets and private details, `factory/test` for the tests and every
landed task's acceptance command) is posted by one of two accounts, chosen by the setting `checks_on`:

| `checks_on` | Who runs the gates | Whose result counts |
|---|---|---|
| `runner` | The runner's pass, on the exact head | The runner's account only. |
| `machine` | The checks machine, in a clean checkout of the exact head | The checks machine's account only. The runner's and the agents' accounts never count for them. |

Either way `factory/scan` and `factory/test` count only from the account `checks_on` names; the checks machine's
other statuses count from the factory's own accounts and from any `status_creators`, and anyone else's is ignored (see
[FORMATS.md](FORMATS.md#statuses)). A missing result is a failure, and `main` is tested alone first: a red `main` fails no change, it is a named wait. In `merge_mode: job` the
machine also grades the change itself (`factory/grader`) and the branch protection requires that grade.

## The two model sides

Authority comes from the GitHub account a role acts as, never from a model's name.

| Role | Side | Account | Does |
|---|---|---|---|
| `spec_writer` | secondary | builder | writes the spec pull request |
| `builder` | secondary | builder | builds inside the spec's files |
| `readback` | secondary | reviewer | says what a build relies on, once, before it, and changes nothing |
| `recut` | primary | builder | narrows a task whose build did not land |
| `sorter` | primary | reviewer | sorts a card nobody gave a kind, once |
| `spec_checker` | secondary | reviewer | reads a spec cold, as a mid-level builder |
| `build_checker` | secondary | reviewer | checks a build on its exact head |
| `plan_checker` | secondary | reviewer | reads a plan or a lessons change cold |
| `spec_reviewer` | primary | reviewer | approves a risky spec |
| `spec_reviewer2` | primary | reviewer2 | the second approval of a risky spec |
| `reviewer` | primary | reviewer | reviews a risky build as the other model family |
| `reviewer2` | primary | reviewer2 | the second review of a risky build |

By default both sides may use one model family; the `cross-family` profile (or `require_two_families`) refuses a
reviewing model of the building family. When a side runs out of attempts the same job runs once on the other side
(`other_family`). A usage limit or a lost sign-in holds only its own side.

## Where state lives

**On GitHub and on `main`.** A card's state is its labels and one comment by the runner; a change's state is its pull
request, reviews and statuses; what has landed is the `Task:` lines on `main`; the rules, the plan and the task
manifests are files on `main`; the page, the heartbeat and the daily summary are an issue and its comments. Why: any
computer can pick the work up, a computer that dies loses nothing, and a stale local file cannot mislead a decision
because there is none to read. Status is computed, not typed. The notes about the code are lines in `.factory/notes.md` on `main`; whether a note is stale is decided when an agent reads it, from the contents of its files in git and never from a date ([FORMATS.md](FORMATS.md#the-notes-about-the-code)).

**In the owner's approval store.** The owner's decisions are write-once records in a folder (`approval_store`), checked
against the owners on `main`, and signed when `approval_public_key` is set. They are the one input that does not come
from GitHub, because an approval must come from a person and not from anything an agent can write.

**On the computer, as working files only.** These are the files the kit tells git to ignore. None holds a card's
state; each can be deleted and rebuilt from GitHub, except the records, which are the history of what agents did.

| Path | What it is |
|---|---|
| `.factory/work/` | The agents' work areas: git worktrees of the project, `task-N` (the build), `task-N.s` (the spec), `task-N.r` (a re-cut) and `review-<PR>` (what a reviewer reads, one for each pull request). A card makes four (spec, its review, build, its review), more when it is re-cut; each is a copy of the project's files, less the ones the owner hid. They are removed when the card is done; a card still in flight keeps them for its next try. |
| `.factory/runs/` | Each run's log and tool-call events, by card. |
| `.factory/slots/` | One file per running agent, so `status` can say what runs and what waits. |
| `.factory/records/` | The hash-chained run records the runner writes and `factory records verify` checks. |
| `.factory/relay/` | The relay's own repository, which the agent cannot reach. |
| `.factory/boxes/` | A container's copy of a worktree (real mode). |
| `.factory/halt` | The team halt marker a security-class block sets; `factory resume` removes it. |
| `.factory/merge-halt` | The merge job's halt marker; `factory merge-job --clear` removes it. |
| `.factory/*.lock` | The runner's lock and the checks machine's (`runner.lock`, `lander.lock`). |
| `.claude/skills/factory-flow-*/` | What `install` writes into a project for a model tool, by its own folder names. |
| `.factory/runner-id` | This clone's own runner id: a clone that has none is a new runner. |
| `.factory/kit` | This computer's path of the kit, written by `install`; the map and the skills name this file and hold no path. |
| `.factory/local-leak-terms.txt` | The private names the scan looks for, never committed. |
| `.factory/factory.db*` | Left by an older version that kept a coordination store; nothing writes it now. |
| `.factory/approvals/` | Where an older set-up kept the owner's records. |
| `.factory/applied/` | The checks machine's ledger of approval records it has acted on. |
| `.factory/page.json` | The page's data, as the last pass computed it. |
| `.factory/planted.json` | Which waves have proven that the hidden checks catch a planted fault. |
| `.factory/scan-state.json` | Where a stopped whole-tree scan had got to, so it can go on after the last file done. |
| `.factory/side_waits.json` | Left by an older version; a side's wait is now read from the cards on GitHub. |
| `.factory/state/` | The code map's files: made from one commit's objects, rebuilt when missing. |
| `__pycache__/` | Python's cache. |
| `*.pyc` | Python's cache. |

The plan check that the queue and the page run keeps its last answer in `.factory/work/plan-check.json`, with the commit of
main, the kit's own code and the settings it was made for; while none of them has changed, the check is not run again.
The checkout it makes lives in the project's own work folder as `.factory/work/plan-*`, and one that a stopped pass
left behind is swept at the next pass once it is an hour old; the sweep never looks outside that folder.

The code map (`factory map`) keeps its files under `.factory/state/map/`, one folder per commit and a cache. They are a function of one commit, read from git's objects and never from the working copy; `map build` makes them, and whatever asks for the map makes them when they are missing. The reader's own pages are [scripts/codemap/README.md](../scripts/codemap/README.md), for a contributor, and [scripts/codemap/INTERFACE.md](../scripts/codemap/INTERFACE.md), for whoever calls it.

## The guard and the container

An agent runs a model tool on the owner's computer. Two things keep it from the owner's sign-in and approvals.

- **The guard** judges every tool call before it runs: fixed rules first (`hook.py`), then the action classifier
  (`classifier.py`, which sees only the action, never the reasoning), and the monitor reads transcripts and notes for
  injection and sabotage (`scripts/monitoring/monitor.py`, which reports and blocks nothing). A block is `halt` (end the turn, park the
  card and halt the team), `block` (count it; the third in a turn parks the card) or `observe` (record it and let the
  call run). `hook_mode` and `hook_rules` set how hard each rule bites. The guard reads commands: it does not stop a
  program an agent writes that reads a sign-in.
- **The container** (real mode) is what does. Each run gets a copy of its worktree and a container with no network but
  the relay's socket (through it, and a proxy to the hosts in `sandbox.network_allow` and to the model tool's own service), an unprivileged user, every capability dropped, a read-only root file system, and the memory,
  CPU and disk limits of `agent_budget`. The project, the approval store, the runner's records and the kit are never
  mounted. `mode: real` makes the runner start no agent outside it, and `factory doctor` checks it works. `practice`
  mode has the guard only, says so on the page, and marks every approval "practice only".

The two-family rule reads the family a review carries in its first line and needs nothing shared between the runner's computer and the checks machine but GitHub.

[THREAT_MODEL.md](../THREAT_MODEL.md) says what each layer stops and what it does not. [REAL-RUN.md](REAL-RUN.md) lists what only a real run of the container and the sign-ins can show.

## The relay

In real mode an agent holds no GitHub token. The runner opens one unix socket per agent run and
knows, from outside, which card and role it serves, so every call through it is stamped with that identity: an agent
id or role in a request is ignored. Through the socket the agent may:

| Request | Does |
|---|---|
| `whoami` | Says the stamped identity. |
| `push` | Copies HEAD of the agent's own work directory into a repository the agent cannot reach and pushes it to the agent's own branch (`task/<id>` or `task/<id>.s`), never anywhere else. |
| `pr` | Opens the pull request from that branch to `main`, or returns the open one. |
| `review` | Submits one review of a pull request on the agent's own card, bound to a head. |
| `api` | Reads a path under `repos/<repo>/`: diffs, checks, comments. |
| `model` | With `sandbox.model_access: relay` only: forwards one request to the model provider with the key the runner holds. |

How the model is reached in real mode is the setting `sandbox.model_access`. With `signin` (the default) each
container holds a copy of its own tool's subscription sign-in and no other, and its model calls go through a proxy to
that tool's service, not through the relay: no API key is needed. With `relay` the relay makes the model calls with the
runner's `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` (metered), and no sign-in is in the container. Practice mode runs on
the tools' own sign-ins, with no container.

The client (`scripts/sfk/relay_client.py`) is the one file mounted into the container; it imports nothing from the kit.
Without a container the agent still runs as the runner's user, so the relay keeps tokens out of its environment and
files but is not a boundary, and `doctor` says which.

## A card's states

A card is in one of seven stages (the label `stage/<name>`). The runner's `decide` function returns the next stage and
the role to run from the facts on GitHub alone.

```mermaid
stateDiagram-v2
  [*] --> intake
  intake --> spec: the card is complete
  intake --> human: the card is not ready
  spec --> build: the spec landed on main
  build --> gate: a pull request is open and ready
  gate --> review: the checks pass
  gate --> build: the checks fail
  review --> human: reviewed on the exact head
  human --> done: a person or the merge job merged it
  build --> human: attempts or rounds used up
  human --> build: a person released it
  human --> spec: a person released it
  done --> [*]
```

| Arrow | The facts that make it | Held by |
|---|---|---|
| intake to spec | the card has a Goal and an Acceptance section | a card with both |
| intake to human | one of them is missing or empty | a card without Acceptance |
| spec to build | `docs/tasks/<n>/task.json` is on `main` | a landed spec |
| build to gate | an open pull request on `task/<n>`, not a draft, with a head that has not failed | an open pull request |
| gate to review | the required checks pass on the exact head | passing checks |
| gate to build | a check failed on the exact head: the builder is run again with the evidence | failing checks |
| review to human | the reviews the risk table asks for are on the exact head; the card waits for a person | an approved review |
| human to done | the pull request was merged by a person or the merge job | a merge by a person |
| build to human | attempts (`max_failures`) or review rounds (`max_review_rounds`) are used up: the card is parked for a person | a card at the limit |
| human to build, spec | a park records its side, `spec` or `build`; the owner's button (or `release-card` on a project with no page) sends the card back to that stage | the release message |

A card also goes to `human` from any stage when an agent account merged a pull request, when its record was edited or
lost a part, or when its text was written by someone without write access. Those are cards a person must look at; the
page says why in three plain sentences.

## The modules

[MODULES.md](MODULES.md) lists every file of the core in the order of the process, one line each, and its test holds
it to the folder.

## Limits

The pictures and tables show the code as its tests hold it, against an in-memory GitHub and stand-ins for the model
tools; how the parts behave against a real GitHub, real model tools and a real cloud account is what
[REAL-RUN.md](REAL-RUN.md) lists for the first real run.

## See also

- [How it works](HOW-IT-WORKS.md): the same parts at work, step by step.
- [The threat model](../THREAT_MODEL.md): what each part guards against, and where it does not.
- [What each file is for](MODULES.md), [commands](COMMANDS.md) and [formats](FORMATS.md).
