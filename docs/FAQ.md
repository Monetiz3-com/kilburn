# Questions people ask

> **Kilburn**: From functional spec to finished software.

This page gets you short answers to the first questions people ask, so that you can decide whether to try Kilburn.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

> **What this page gets you:** short answers, each with a link to where the full answer is.
> **Who it is for:** a careful engineer, or an owner who does not write code, deciding whether to try the kit.
> **What you need first:** nothing; a few minutes to read.

Short answers to the questions a careful engineer and a non-technical owner ask first. Each links to where the full
answer is. The short version: Kilburn is in beta and has not yet run on a real project, so start on a practice one.

## Is it ready to use?

Kilburn is in beta, ready to try on a practice project. Every step is tested against an in-memory GitHub, real `git` and
scripted stand-ins for the model tools; the first run with real model tools and a real GitHub is next, and it is two tiny waves,
one trivial task each, on a practice repository ([FIRST_HOUR.md](FIRST_HOUR.md)). A page of its own lists
[what only that run can show](REAL-RUN.md).

## What does it do, in one paragraph?

You describe what you want in a chat with a planning model. It writes a requirement, a plan and small tasks into your
repository, and you approve them. For each task, one model family writes the spec and its tests and builds it; a
script tests every change on its exact version; risky work is reviewed by the other family; you approve each change
on a status page; the script lands it, stages it and, on your word, releases it. GitHub is the only record
([How it works](HOW-IT-WORKS.md#the-steps-at-a-glance)).

## Is it safe?

Start on a practice project; the kit has not yet run on a real one. It refuses an agent's push to `main`, merge or
approval, and every decision reads GitHub, not what an agent says ([FAULTS.md](FAULTS.md)). But in practice mode an agent that sets
out to read a sign-in on your computer, or to approve its own work, can get past the guard (a check Claude Code runs
before each command its agent runs); only real mode's container is built to stop that, and it has been tested with scripted
tools and has not yet been run against a real container tool. [THREAT_MODEL.md](../THREAT_MODEL.md) says what is defended and what is out of scope.

## What is practice mode, and what is real mode?

Practice mode is the default. Agents run as you, on your computer, and a guard on each tool call stops the common
mistakes (a push to `main`, a merge, a plain read of a sign-in). It does not stop an agent determined to get round it,
so use it on a practice repository, with tokens you delete afterwards. The pre-push secret scan is a local hook an agent's own `git` can skip; GitHub's push protection is the stop that does not. Real mode runs each agent in one of two
places: in a container that holds no sign-in and no approval folder (where your approval records are kept) (the default,
which refuses to start an agent outside it), or, by your recorded choice (`factory choose where this-computer`, approved
on the page), on this computer with the reach of your account. The table in [what you need](../README.md#what-you-need)
says what holds in each.

## Do I need Docker?

For practice mode, no; for real work on this computer by your recorded choice, no; for real work in a container, which
is real work's default, yes. The two model tools (Claude Code and Codex) do not need a container tool. Real mode needs
Docker or Podman only when its agents run in a container, the stronger of its two ways: a container is a sealed box on
your computer in which the agents' code runs, away from your other files and your passwords, and real work set up that
way refuses to start an agent outside one. By your recorded choice, real work can instead run its agents on this
computer with no container tool, with the reach of your account ([what you need](../README.md#what-you-need)). Kilburn
does not set containers up yet.

## What does it cost?

In practice mode the two model tools run on subscriptions you already have (for example Claude Code and Codex), on your
own computer, with no API keys. Real mode runs on the same subscriptions (in a container, each holds only its own tool's
sign-in); the option of sending model calls through the kit's relay (in real mode, its process that acts for an agent on
GitHub and, with API keys, makes its model calls) with an API key is metered. Neither mode uses GitHub Actions minutes:
set-up writes no scheduled workflow, and `doctor` flags one it finds. If you choose to run the checks on a machine in
your own cloud account, that account's charges apply; the template switches that machine (the checks machine, which
otherwise runs on your computer) off when idle and needs a spend alert, which tells you after money is spent and is not
a cap ([FAULTS.md, fault 12](FAULTS.md#12-cost-that-runs-away), [MACHINE.md](MACHINE.md)).


## Does it need API keys?

No: each model tool signs in with its own subscription, in both modes. An API key is the option `sandbox.model_access: relay`, for real mode only; the relay then refuses to forward a model call without `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` on the runner
([FAULTS.md, fault 12](FAULTS.md#12-cost-that-runs-away)). The two agent GitHub accounts each need a
GitHub token, and you need `gh` signed in as yourself. A service your project uses (a database, a deploy target)
keeps its secret in a secret store; set-up asks where it lives, never its value ([README](../README.md)).

## What happens to my secrets?

An agent gets an allowlisted environment: no service secret reaches it, it gets a home folder with no GitHub sign-in,
and only its own role's token. The commands that test a change get no token. Output that looks like a secret is
withheld from what the kit posts to GitHub, an agent's push with a secret in it is refused, and a change with a secret in it fails its scan check. What is not covered: the model tool's own sign-in
still reaches the agent, and the built-in scan missed 2 of 16 planted secret shapes
([FAULTS.md, fault 9](FAULTS.md#9-a-secret-reaches-an-agent-a-log-the-page-or-main)).

## Where does my code go?

Kilburn itself sends your project to one place: GitHub, where your repository is hosted, through `gh` and `git` (its
cards, pull requests, reviews, comments and status page carry titles, text and diffs there). The only other commands it
starts that send anything out are ones you give it: your release commands (`staging_cmd`, `verify_cmd`,
`production_cmd`, `rollback_cmd`), which send the built project wherever they send it, and `summary_cmd`, which gets a
short daily summary of what waits for you. It computes its code map on your machine. The model tools it starts (Claude
Code and Codex) send the code they work on to their providers, as they do whenever you use them; with API keys through
the relay, the relay makes those calls for them. If you run the checks on a machine in your own cloud account, your code
is checked there too. Public or private, a project is treated the same ([the threat model](../THREAT_MODEL.md) says what
each part can reach).

## What if the agents are wrong?

Most mistakes are caught at the spec, where they are cheap: the tests are written first and must fail before the code
exists. The build may not change them, a script judges it, and risky work is reviewed by the other model family. A
task gets three tries; then it is cut narrower, tried once by the other family, and parked with a plain choice for
you ([FAULTS.md, faults 4 and 7](FAULTS.md#4-a-test-that-cannot-fail-or-a-pass-claimed-without-proof)). Tests and
reviews can both miss things; you still approve every change.

## What if I approve something that turns out to be wrong?

Each landing is staged and verified when a staging command is set, and production moves only on your record, to a
version that passed staging. If production's check fails soon after a release that changed no data, the checks machine rolls
back by itself and says so; otherwise it asks you. The kit does not roll data back
([FAULTS.md, fault 10](FAULTS.md#10-a-broken-release-stays-live)).

## Do I need to be technical?

The aim is no: you talk to the planning chat, and you approve on the page: with buttons when the checks run on a machine
in your cloud account, otherwise by copying one command from it. Today the first hour still asks you to have Python,
`git` and `gh` on your computer, sign in two model tools, merge one pull request, copy one line into your terminal to
approve, and start and stop two loops ([FIRST_HOUR.md](FIRST_HOUR.md)). Approving in practice mode needs a terminal window on your
computer: with none, practice mode is not left and real work does not begin, and the demo (`factory demo`) needs none. No non-technical owner has tried
it yet.

## Can I use it on an existing project?

Yes, by design, but only tried on a copy in simulation. `adopt` records what the project has and the tests its must-keep
command lists (nothing yet checks them later). The factory then starts in observe mode: it reports what it would do and
lands nothing of the project's while the old process stays in charge. A step-by-step cut-over hands landing over when
you are ready. An install or set-up that turns one of the project's checks red is undone
([FAULTS.md, fault 17](FAULTS.md#17-adopting-a-project-breaks-what-works)). A project whose main holds a link that
leaves the project is refused by every change's grade, and `factory doctor` names it as a problem before any job, with
the path: replace it with a copy or remove it ([the first week](EXISTING-PROJECTS.md#7-the-first-week)).

## How do I stop it?

Press Ctrl-C in each of the two terminals. The runner stops every agent it started: it ends their process groups and
says how many (`tests/test_stop_stops_everything.py`). A second Ctrl-C does not wait for the grace period. Nothing
starts again until you run the loops again, and they pick up from what GitHub shows. If a safety block halted the
team, the page offers "Start again" ([FIRST_HOUR.md](FIRST_HOUR.md)).

## What does a finished set-up write?

Set-up writes only on your yes. `factory fresh uninstall` lists the same things with the undo of each ([COMMANDS.md](COMMANDS.md)). It writes `.factory/config.json`; the card template in `.github/ISSUE_TEMPLATE`; `docs/plan` and `docs/program`; `.factory/lessons.md`; the note for tomorrow in `.factory/work/handover`, and `.factory/work`; the rules you said yes to, in `.factory/packs/project`; your private names, in `.factory/local-leak-terms.txt`; lines in your `.gitignore`; `.factory/kit` and `.factory/state`; skills folders named `factory-flow-`; `.git/info/exclude`, `.git/kit-setup-digest` and `.git/kit-made.json`; a records folder beside the project; your key to approve and the address of the project you confirmed; the `.factory` folder itself; and, on GitHub (GitHub was not looked at without a token), the pinned page issue, the labels, the open cards and the task branches, the protection of `main` and two refs the kit keeps. Where the kit kept no record, the list shows where to look and gives no delete command: the list is not a full undo. It leaves your code, tests, build files, workflows and README text alone.

## How do I remove it?

`factory fresh uninstall --undo all` removes everything the kit can show it made in the project and the home folders: it prints the list first, asks you to type `all` once, and checks each item again as it goes. `factory fresh uninstall` alone lists what the kit made with the exact undo of each, and removes nothing; `--undo NUMBER:TOKEN` removes one item. What on GitHub may be yours or the kit's is listed with where to look and no delete command: the kit never runs those. To go back by hand, delete the skill folders whose names start with `factory-flow-` (for Codex in `~/.codex/skills`; for Claude Code in the project's `.claude/skills`, or `~/.claude/skills` on a project with its own instruction file; a folder in your home serves every project on the computer), then the settings under `.factory/`, the map between the kit's markers in `CLAUDE.md` and `AGENTS.md`, and the agent accounts' tokens ([FIRST_HOUR.md](FIRST_HOUR.md)).

## What does it not do?

It is not an editor or a pair programmer: it is for work you hand over, not code you read as it is written. It drives
two model tools (Claude Code and Codex) and no local models, works with GitHub only, has no graphical interface beyond
its status page, and does not roll back data. It reads a very large codebase through its code map, built by a program
(`factory map find`, `factory map show`; [LARGE-PROJECTS.md](LARGE-PROJECTS.md)); a model-written description of the
code is built and off by default, and search by meaning is planned, not built ([COMPARISON.md](COMPARISON.md#where-this-kit-stands)).

## How was it tested?

Thousands of tests run against an in-memory GitHub, real `git` and scripted stand-ins for the model tools. A fast set
runs before every push, and the full set before a landing. Each step of the flow names the tests that prove it, and that
table is written from tests that pass ([FLOW.md](FLOW.md)). Red-team scenarios hold each threat
([THREAT_MODEL.md](../THREAT_MODEL.md)). Fresh agents walked the documents literally on a frozen copy in go-ahead
rounds. The go-ahead needs two clean rounds in a row, and a go-ahead round is clean when it finds nothing serious and
nothing medium; low-risk findings are kept in the ledger and fixed later (the owner's decision of 27 November 2026).
None has counted towards the go-ahead yet ([the ledger](program/BUILD-LEDGER.md#go-ahead-rounds)). All of this was done
by one family of models; the first real run, on a practice repository, is next.

## Why two model families?

A model rates its own work too kindly and shares its own blind spots. A model of another family, which did not write
the code, is a cheap independent reviewer. The kit asks for that on risky builds by design, and set-up allows
one family on both sides only after an explicit yes; plain builds are checked by the family that built them, under
another account
([FAULTS.md, fault 6](FAULTS.md#6-one-model-family-checks-itself), [WHY_IT_WORKS.md](WHY_IT_WORKS.md)).

## Why GitHub as the only record?

So that every hand-off is a state anyone can read and nothing depends on a chat or one computer's files. Which
account did what, on which commit, with which check result is recorded by GitHub, not by an agent. Stop the loops and
start them on another computer, and they carry on from what GitHub shows. The cost is that the kit works with GitHub
only ([HOW-IT-WORKS.md](HOW-IT-WORKS.md)).

## Can an agent approve, merge or release?

No. Agents may push to task branches, never to `main`. Only the checks machine lands, and only on your record for that exact
version; a GitHub review by an agent never counts as yours, and an agent's login can never be listed as an owner
([FAULTS.md, fault 1](FAULTS.md#1-an-agent-approves-or-lands-its-own-work)). The chat you plan with acts as you, so it
is told never to approve, land or release for you, and you run the approval yourself.

## What does the owner see?

One status page, computed from GitHub, that names the version of `main` it read. What waits for you comes first, each
item with a plain choice; then what is in progress, what waits and why, and what landed. A short daily summary says
what waits and where the page is ([FAULTS.md, fault 14](FAULTS.md#14-a-status-page-or-document-typed-by-hand-or-gone-stale)).

## How does it compare with other tools?

Others are mature, widely used and more flexible; this kit is new, in beta. It is ahead on a few rules held by code (tests
first and judged apart, a second family on risky work, approval tied to one version, staged and reversible releases)
and behind on real-world use, model choice, hosts and benchmarks. [COMPARISON.md](COMPARISON.md) has the sources and
when to use something else.

## What is the licence?

Apache 2.0 ([LICENSE](../LICENSE)).
