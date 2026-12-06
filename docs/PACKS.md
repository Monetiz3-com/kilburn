# Packs: adding your team's own knowledge to the kit

> **Kilburn**: From functional spec to finished software.

This page gets your team's own ways of working into Kilburn, as a pack, without changing the kit. Kilburn knows how to
plan, build, check and land work. It does not know your team: how you run your tests, which servers you start by hand
first, what your folders and words mean. A **pack** is where you write that down, as files, without changing the kit.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

## What a pack is

A pack is one folder on `main`, under `.factory/packs/<name>/`. It holds only text:

```
.factory/packs/team/
  pack.json                 its name, one sentence about it, and the paths it applies to
  skills/run-tests.md       how the agents do one thing on your project
  conventions/errors.md     a short rule for an area of the code
  servers/database.json     a server to start before some tests can run
  profiles/scalatest.json   how your test runner is started and how its result is read
  glossary.md               your own words, one `term: meaning` per line
  closed.json               paths your team has frozen, each with its reason
```

The six parts are `skills`, `conventions`, `servers`, `profiles`, `glossary.md` and `closed.json`; a pack may leave any
part out, and a folder that is none of them is a problem. The reader (`scripts/teampack/reader.py`) keeps these limits:
a project may have at most `10` packs, each of at most `60` files, each file of at most `20` KB, and a command a pack
would run may be at most `500` characters. A file that is a link, is too big, sits in a pack of too many files or holds
a secret or a private word is left out, and `factory pack list` and `factory pack check` say which and why.

## Who may change a pack

Only you. A pack changes through a change of its own: `factory pack open` (or `factory pack add`) opens a pull request
and a card, the planning model's checker reads it, and **you approve it on the page** before it lands, like the
settings and the lessons. A builder's pull request can never touch `.factory/packs/`: the merge job refuses it and the
agents' guard stops the edit. Everything in a pack is read from `main` only, never from a working copy.

Before you approve, the page tells you in words what the change adds (how many skills, servers and so on), lists the
commands of the parts that list them, and says what is wrong with it. At this commit skills, conventions and the
glossary run no command; profiles list two (one test and all tests); and a server lists its `start`, `ready` and `stop`,
each in full. Those run on the computer that runs the factory, when `gate_servers` or `agent_servers` names the server,
so read every one before you approve. None of them has been run when you read it: after you approve, at the landing step, each server of the change is started, waited for until ready and stopped once, where a gate's servers from main run (on the machine, in a clean environment), and a change whose server does not come up does not land: the card says it did not pass its proof, and which server and its last lines; your approval of that exact version stands, and the proof is tried again when main moves.
Skills, conventions, the glossary, servers and closed paths cannot take a rule away: nothing in them turns a check
off. What the gate takes from a pack's servers (it starts them) and what the merge job's guard and the plan check take
(closed paths) only add to what a change must pass. **A profile is different: it changes how the gate runs and reads your tests.** A
profile of a pack sets only how its own tool runs and reports: `all_cmd`, the command that runs one test, and the
patterns that decide whether a test ran, did not run or failed; its `settings` fill the gate settings your
`.factory/config.json` does not set. It cannot say which files count as acceptance tests or how code is judged: those
are the kit's profiles and the gate's paths, and a key of that kind is refused. `factory pack check` reads its
fixtures and patterns, and it is proved only at the landing step, after you approve: it must read its own recorded output
right. Read a profile change as you would read a change to the gate.

## What is only read, and what is checked

Each part is owned by code that checks it, lists the commands it would run and, for the parts the kit acts on, proves
them. At this commit the parts stand like this:

| Part | Used by | Checked by `factory pack check` | Proof before it lands |
|---|---|---|---|
| `skills` | read into the prompt of the roles it names, after the kit's own skills | yes: name, description, roles, paths, size | none (text only) |
| `conventions` | read into the prompt of the roles that write a spec or code | yes: `paths:`, `from:`, size | none (text only) |
| `glossary.md` | read by `factory plan brief` | yes: one `term: meaning` per line, size | none (text only) |
| `servers` | the servers named in the settings `gate_servers` and `agent_servers` | yes: `start` and `ready`, only the keys a server knows, the servers it needs exist and do not loop, no secret in `env` | yes: after you approve, at the landing step, it is started, waited for until ready and stopped; a change whose server does not come up does not land |
| `profiles` | the gate, which runs the tool of a profile of a pack and reads its output with the profile's patterns | yes: the keys a pack may set, the patterns, `all_cmd`, a name of its own, and that its fixtures are read as they say | yes: it must read its own recorded output right; the planted-fault proof is added when it lands |
| `closed.json` | the merge job's guard for a task's change, and the plan check | yes: a list of `path` and `reason`, size | none (text only) |

So at this commit a profile is checked, and proved only at the landing step, after you approve. When the owner of another part lands,
this table changes (a test in `tests/test_packs_doc.py` trips the day it does).

A skill has front matter with a `name` (`<pack>-<file>`) and a `description`, and may name `roles:` and `paths:`; it is
read up to `4000` characters, and a prompt takes at most `12000` characters of all of them. A convention is at most `60`
lines with `paths:` and a `from: <file>::<name>` naming the code it was taken from, and is marked when that code is gone
from `main`. A glossary holds at most `200` lines of at most `300` characters; a word the kit already uses is not
redefined (the kit's meaning wins). A profile is `.factory/packs/<pack>/profiles/<name>.json` with the keys `about`, `all_cmd` (required), `settings`
(only `acceptance_test_cmd`, `acceptance_norun_patterns`, `acceptance_ran_patterns`, `acceptance_passed_patterns`, `acceptance_failed_patterns`, `acceptance_empty_patterns`, `runner_files` and `runner_lines`), `fixtures`, `test_roots` (a `*` is one folder of any name: `src/*/scala/` is the source set of a test, whichever the project keeps its tests in), `launcher`, `module_form` and `expects`; a profile
may not have the name of a kit profile. A server recipe is `.factory/packs/<pack>/servers/<name>.json` with `start`,
`ready`, `stop`, `limit_seconds`, `needs`, `env` and `for`; `start` and `ready` are required.

## The commands

| Command | What it does |
|---|---|
| `factory pack list` | The packs on `main`: what each is for, what it holds, where it applies. |
| `factory pack check` | Reads every pack on `main` and names each problem. |
| `factory pack add NAME` | Copies one of the kit's packs (`jvm-sbt`, `jvm-maven-gradle`, `react`) into your project and opens the change. |
| `factory pack open` | Opens the change for the pack files you wrote or edited. It checks them first and says what to fix. |

## Writing your own pack: a worked example

A team has a Scala service and wants its agents to follow two rules. It writes, in its project folder:

`.factory/packs/team/pack.json`

```json
{
  "name": "team",
  "summary": "How our team runs its tests and what our words mean.",
  "applies_to": ["src/**"]
}
```

`.factory/packs/team/skills/run-tests.md`: the name is the pack's name, a dash and the file's name.

```
---
name: team-run-tests
description: Run the tests of the team's service once and read the result.
roles: builder
---

## Do

Run `sbt -batch test` and read the last lines of the output.
```

`.factory/packs/team/conventions/errors.md`: `paths:` says where it applies and `from:` names the code that shows it.

```
---
paths: src/**
from: src/Payments.scala::settle
---
We never swallow an error. A function that can fail returns an `Either`; we do not throw.
```

`.factory/packs/team/glossary.md`:

```
ledger: the table that records every payment, never edited by hand
settlement: the nightly job that closes a day of payments
```

Then it runs, from the project's path:

```
factory pack open
```

If a file does not read clean (a missing `pack.json`, a secret, a file too big), it says so and pushes nothing. When
it reads clean it opens a card; the page then shows the owner what it adds (here `1 skill, 1 convention, 1 glossary`) and each
command the pack would run (none here), and waits. After the owner approves, the pack is on `main`, and `factory pack list` shows it.

To change a pack later, edit its files and run `factory pack open` again; one pack change is open at a time.

## The packs the kit ships

`jvm-sbt` (a Scala or Java project built with sbt), `jvm-maven-gradle` (Maven or Gradle) and `react` (a React interface).
Each says how to run that kind of project's tests once and read the result, and each carries a server recipe:
`jvm-sbt` and `jvm-maven-gradle` a `postgres` server (a container started with `docker run`), `react` a `dev-server`.
The page shows those commands (see above), so read them before you approve. The shipped packs carry skills and servers and
no profile: the kit already has profiles for sbt, Maven, Gradle and the common test runners, and a profile of a pack is
for a runner the kit does not know. `factory pack add NAME` copies one into your project and opens the change; you may edit the copy before it lands, since it becomes your own.
