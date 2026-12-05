# Showing Kilburn on a copy of your project (about 45 minutes of your own work)

> **Kilburn**: From functional spec to finished software, built and checked by two AI models.

This page is for an owner who wants to show a design partner Kilburn taking over a half-built project: on a throwaway
private copy, from set-up to a change landing after the cut-over. Every step below is one the tests walk through the
real command line, with stand-ins for GitHub and for the two AI tools; the lines after "You see" are lines those walks
check in the output, and the times are ranges from two walks of different copies. The page does not say how long the
two model tools take with real work: that has not been measured (set-up says a first wave takes a few hours), so
the estimate in the title is your own work, and the partner sees the first card start rather than finish. No real run has shown
any of it yet.

## Before you start

You need Codex and Claude Code, each signed in on the subscription you already have, and `gh` signed in as you; a
terminal; a GitHub organisation you administer, to hold the copy; GitHub accounts for the agents (two will do: the
builder, and a reviewer that also lands work, see [two accounts](TWO-ACCOUNTS.md); the walk uses three: the builder, the
reviewer and the account that lands work); and a project that has a git history, tests and a plan of some kind (a roadmap
file or a board written as plain text). Choose a copy whose tests run in a minute or two: set-up runs them
several times for each check, once as the project is and again with a fault planted. Run everything in practice mode, on a copy you can delete: practice mode does not
protect the project from the agents ([KI-2](KNOWN-ISSUES.md#the-issues)).

Before the chat starts, in the terminal you start Codex from (a new empty folder), put each agent account's token in its
variable (`FACTORY_BUILDER_TOKEN` and `FACTORY_REVIEWER_TOKEN`, as [the first hour](FIRST_HOUR.md#3-give-each-account-its-token)
says, step 3): the chat you start there has these tokens and no other terminal does. Without them set-up cannot open
its pull request as the builder.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder;
`$KIT` is the folder the kit was cloned into. The times are ranges from two walks, with nobody typing: they vary more
with the copy (how long its tests run, how large its `main` is, whether the code map exists yet) than with its size, so
rehearse on the copy you will show, and add the time you spend reading and typing. Most of the time of a whole walk is
steps 9 to 11, the passes of the runner and the checks machine. The names and the numbers on this page
(`auto-merge.yml`, `agent-ready`, `#2`, `#8`) are those of the walk's own project: yours differ.

Open a second terminal, the loop terminal of [the first hour](FIRST_HOUR.md#5-merge-the-settings-pull-request-then-give-the-tools-their-skills),
in the folder of the copy, set `KIT` and put the same two tokens in it, and add the token of the account that lands work,
`FACTORY_MERGE_TOKEN`: with two accounts your own login lands the work (`export FACTORY_MERGE_TOKEN=$(gh auth token)`);
with three, as the walk does, it is that third account's own token. Run `factory doctor` in step 3, and every command
from step 9 on, in that terminal; keep the merge token out of the terminal the chat starts from. Without it, doctor says
`PROBLEM The token of the account that lands work does not work` instead of finding nothing.

The day before, rehearse: run `factory demo` and steps 1 to 4 below on a copy, so that the tokens, the sign-ins and `gh`
are known to work.

## 1. Make a throwaway private copy

Push the project, with its history, to a new private repository in the GitHub organisation you administer, and clone it
into a folder. The old
repository, its branches and its workflows are not touched by anything below; the copy is what Kilburn sets up. Say to
the partner that the owner of a real project does the same on the real repository on the fourth day
([the first week](EXISTING-PROJECTS.md#7-the-first-week)).

## 2. Open Codex in a new empty folder, with the copy's path

In a new empty folder open Codex and say the first line of [your first day](FIRST-DAY.md#2-say-the-first-line), naming
the copy's path. Codex may ask your approval for its own `gh` and `git push` calls and for the call that carries Claude
Code's critique of the plan ([KI-42](KNOWN-ISSUES.md#the-issues)): approve them, they are the chat's, not the agents'.
The chat is Codex, so the arrangement is the default one: Claude Code builds, Codex reviews, and the
plan that Codex writes is checked by Claude Code, the side that is not the chat's.

## 3. Set-up, in practice mode

Command: `factory setup`, run by the chat in Codex, or by you at a terminal. With an answers file the chat writes, it asks
about a dozen questions; with none, about two dozen. The questions you answer by typing are these, in this order; the chat
answers the rest from your project ([your first day](FIRST-DAY.md#2-say-the-first-line) says which). How long it takes with
a person reading and answering has not been measured. Say what the partner should see being asked:

- the same repository, `n` to "use two GitHub accounts, not three" (the walk uses three), and `practice`;
- does anything build or go live by itself when a change is merged: `no`, and then you type the words it asks for, `no,
  nothing goes live here`; a project with a cloud tool on the path asks first whether a command can change anything in a
  cloud account or on a server: `no`, and you type `no, nothing here reaches a cloud`;
- hide the old instruction files from the factory's agents: `y`; of the lines it offers from them, you take none;
- the table of what it decided: `y`; write it: `y`; send the settings to GitHub now: `y`.

**You see:** `I found the cloud tools aws`; `Can any command of this project`; `its own merge process on a timer (the workflow auto-merge.yml merges by itself)`; `Hidden from the factory's agents: AGENTS.md, CLAUDE.md`; `a fresh copy of your project needs its packages installed first, so I will run npm install`; `not db:migrate, db:seed`; `opened the settings pull request`.

Take the partner through the three things worth reading aloud: the timed workflow that merges by itself is named (it
will block the cut-over); the two instruction files that disagree are hidden from the agents and kept in the project;
and an agent may run the project's test script and not its database scripts, by name. Then merge the settings pull
request on GitHub, pull `main`, and run `factory doctor`.

**You see:** `Doctor found nothing that needs you.`

Time: set-up from about half a minute to a few minutes, and doctor from a few seconds to under a minute (the code map is made the first time it is needed).

## 4. Install the skills

Commands: `factory install --tool codex` and `factory install --tool claude-code`. They write the kit's skills into each
tool's own folder, outside the project, and leave `AGENTS.md` and `CLAUDE.md` alone. Time: under half a minute each.

## 5. Adopt

Command: `factory adopt`. It records what landed, what is open, and how long the project's tests take, and proposes the
measured settings in a pull request you merge, and pull `main` again.

**You see:** `4 open pull requests (4 not ours, left alone)`; `opened the settings pull request`.

Say to the partner: the pull requests of the old agent and of a person are not touched. Time: about a quarter of a minute in one walk, and longer when the project's tests are slow, because it runs them.

## 6. The map

Command: `factory map show`. It names the areas of the project, the languages it reads and the share of the imports it
could follow, and how many files there are. Time: a few seconds.

**You see:** `| data |`; `| lib |`.

## 7. The old plan

Commands, with the roadmap file's own name:

```
factory oldplan look
factory oldplan take ROADMAP.md --under Tasks
factory oldplan evidence EVIDENCE.json
```

`look` names the files that look like a plan. `take` reads the rows under one heading as requirements and says what it
did not take: a row that says done is no requirement, it is for the evidence. The chat then writes a file of verdicts,
each with a file of the project and a line quoted from it, and `evidence` keeps it.

**You see:** `Proposed, not approved`; `Nothing was stored`; `Already there: 2 task(s)`; `T-04 (nothing yet)`.

What the partner should notice: a verdict whose quoted line is not in the file it names is refused in words and nothing
is stored; the tasks the old plan said were done and are not there become first work; and the kit says in so many words
that a quote proves only that the line is in the file, not that the task is done ([KI-43](KNOWN-ISSUES.md#the-issues)).
Time: a few seconds each.

## 8. A requirement, the Master PRD, and one wave in one area

The chat writes the requirement, the Master PRD with a trace (for each requirement, the files it touches with a line
copied from each, or the words that nothing exists for it) and one wave file with one task in one area. Then:

```
factory plan check
factory plan open
```

If `plan open` lists words that look like names, say yes to them yourself, at the terminal, with `factory names --yes
DIGEST` (the line it prints). The plan change is checked by Claude Code and waits for your typed approval, which the
status page prints filled in (an approve-local line), typed in your own terminal.

**You see:** `plan check: ok`; `R-1 is partly there`; `R-4 leaves the area root`; `Said yes to`; `opened card #501`.

The plan files are the factory's own: the plan change lands even in observe mode, which is why the card of step 9 can
open. Time: seconds for `plan check` and for `names`. On a large `main`, `plan open` can take minutes and can stop
part-way, saying "Run the same command again to go on": run it again, as many times as it asks, until it finishes.

## 9. One card, from its spec to "approved, lands after the cut-over"

Commands, repeated until nothing moves: `factory run --once`, then `factory machine --once`. The runner opens the card
and has the spec written, checked and reviewed; the checks machine grades it; you type the approval the page prints.
Nothing of your own process is touched: the factory is in observe mode.

**You see:** `1 approved change ready; lands after the cut-over`; `Observing only: change #8 would have passed. The old process still decides what lands.`; `not created by the factory`.

Open the status page, which is an issue on GitHub (`factory status` in the terminal lists the cards): it says what the
factory would have done, which changes are the old process's and left alone, and where the cut-over stands. With real
tools one pass can take many minutes: run `factory run --once` and `factory machine --once` again until the page says
nothing moved.

## 10. The cut-over, step by step

Command: `factory cutover`, and type `cutover` when it asks. It checks eight steps in order and stops at the first one
that is not true. The partner should see three refusals, each in plain words with the way back. Which ones you see depend on the copy: the
refusal for a timed workflow only if the copy has a workflow on a timer; the refusals for the label and for the agents
only if the settings name an old queue label and the old agents' logins, which a copy with no old queue does not have
(then you say so, below):

1. The old process's timed workflow that merges is named, and what to do: remove it, or its schedule, from `main` (a pull
   request you merge).
2. The old queue's label is still on changes (`labelled agent-ready: #2, #3, #4`): take it off.
3. The old agents still have open changes (`still have open changes: #2, #3, #4`): close them. The pull request of a
   person never blocks, and is not named.

When the project has no old label, workflow or agents, say so by `factory cutover --none label`, `--none workflow` and
`--none agents`, typing each time `there is no old label` (or `workflow`, or `agents`); the steps then say that you said
so. Step 7 opens a settings pull request that makes the factory the one that lands work: merge it. Step 8 is `factory
protect --apply`, then merge the pull request that adds the owners file.

**You see:** `step 1 is not true yet`; `on a timer`; `labelled agent-ready: #2, #3, #4`; `still have open changes: #2, #3, #4`; `The way back, if anything goes wrong`; `there is no old label`; `and you said there is none`; `every step is done; the factory lands changes`.

Every refusal says the way back, and so does the first run: run set-up again so the old process lands, merge what it
proposes, put the old checks back in the branch protection, and give the old queue its label again on its changes. The
command for the first of those is `factory cutover --back`: it starts the list again, and, once the factory lands
(step 7 merged), it opens the settings change that gives landing back to the old process, which you merge
([the first week](EXISTING-PROJECTS.md#7-the-first-week)).

## 11. The approved change lands

Run `factory run --once` and `factory machine --once` again. The card that waited lands, by the checks machine's own
account and not by an agent; the pull requests of the person are still open; the page no longer says the factory is only
observing. On the copy of the walk this is the pass that takes longest, because each change is graded in a copy of the whole
project.

## 12. The status page, and leaving

The status page, the issue on GitHub that the factory writes, is the owner's view: what waits for you, what landed, what is
held and why; `factory status` lists the cards in the terminal. To leave, `factory fresh
uninstall` lists everything the kit made, with the exact undo of each, and removes nothing ([KI-26](KNOWN-ISSUES.md#the-issues)).

**You see:** `Nothing was removed`.

Time: from a second to about a quarter of a minute (the walk requires under half a minute on a copy of twenty thousand files). Then delete the private copy.

## What to say about the limits

Say it first, before the steps: Kilburn has not run on a real project; the walks use a stand-in for GitHub and for the
two AI tools; the guard of Codex is wired and shown with a stand-in only; and practice mode is not safe against an
agent that sets out to be unsafe ([KI-2](KNOWN-ISSUES.md#the-issues), [KI-4](KNOWN-ISSUES.md#the-issues)). The whole list,
with what to do meanwhile, is [the known issues](KNOWN-ISSUES.md); what only a real run can show is
[REAL-RUN.md](REAL-RUN.md).

## If something goes wrong

- A command that refuses says why in words and changes nothing: read the line, do what it says, run it again.
- `factory doctor` names each problem of the settings and what to do about it.
- A cut-over step that is not true yet is not a failure: it is the list working; fix what it names.

## Next

- The first week on a real project, day by day: [EXISTING-PROJECTS.md](EXISTING-PROJECTS.md).
- Your own first day: [FIRST-DAY.md](FIRST-DAY.md).
- Every command of this page, with its arguments: [COMMANDS.md](COMMANDS.md).
