# Kilburn: what it is, in the words every document uses

> **Kilburn**: From functional spec to finished software.

This page gets you the one source of the name, the tagline, the short description, the problems Kilburn answers and what
it does about each. The line above is quoted, word for word, under the title of each reader-facing document that carries
it, and `tests/test_doc_positioning.py` holds each of those to this page. The name is for the documents: the repository,
the `factory` command, the package names and the copyright line keep theirs.

## The name and the tagline

**Kilburn**

**From functional spec to finished software.**

Named after Tom Kilburn, who wrote the first program to run on an electronic stored-program computer, in Manchester in 1948.

Kilburn, the project, is about what it takes to ship programs now that models write them.

## The description

Give Kilburn a goal or a functional spec, and it turns it into a plan, technical specs with tests written first, and
working code, delivered task by task by two AI model families, Claude Code and Codex, that check each other's work,
until every requirement has landed or is set aside with a reason. Each move between steps is checked by the pipeline's
own scripts, not the models; the tests that judge a change come from the main branch; in a project Kilburn set up, the
other model family approves every specification [except a small or urgent card's](HOW-IT-WORKS.md#4-spec-approval) and reviews every
risky build; and by default nothing lands without the owner's recorded approval. For new products and large existing
projects alike, on the model subscriptions you already have; an open-source beta.

## Why building with frontier models breaks down

Each is a challenge anyone building with frontier models meets, and each was met by the build of Kilburn itself,
which AI agents did; [the build ledger](program/BUILD-LEDGER.md) records every one.

1. **Agents report success that is not there.** A build landed with its acceptance test failing: its settings loaded
   a plug-in that printed a pass and ended the run. Earlier, tests had proved a helper, not the real path.
2. **The model that wrote the code also judges it.** A reviewer of the same family shares the writer's blind spots;
   every check of Kilburn itself so far was made by models of one family.
3. **Context dies with the chat.** Hand-offs lived in chat messages, and some were lost: sixteen fixes sat unreviewed
   while both sides waited on a message that never arrived.
4. **Agents working in parallel break each other.** Twenty agents on one branch turned it red four times in two
   hours, and the same commit passed on one machine and failed on another.
5. **Scope creeps, and unfinished work rides along with finished work.** One branch held every task, so no verdict
   could land alone, and a frozen version carried tasks with open faults.
6. **What works on a small project says nothing about a large one.** On a large code base the first try gave a scan that
   ran for a very long time with no sign of life, checks that could not run the project's own tests, and no map to plan
   from.
7. **The same hole is patched again and again,** one bad form at a time, until the list of bad forms was replaced by
   one rule that allows the good form.
8. **The process is built for engineers, and whoever runs it steps round it.** The set-up guide assumed a person at
   home in a terminal, and the agent coordinating the build pushed a failing version.

## What Kilburn does about it

One answer for each challenge, in the same order. Each is true of the code today.

1. **Tests come first, and a script judges.** A spec's acceptance tests must fail by running before the code exists, may
   not import the code they judge, and are read from `main`, never from the change. For the two Python profiles the
   judge runs them with `main`'s settings from a copy outside the change's tree. Still open: a build written to forge
   the test runner's own report from inside the run. The check does not stop it; what stands against it is your approval
   and, for a risky build, the second family's review. See [project status](../README.md#project-status).
2. **Two model families, each checking the other.** The planning side and the building side are different families,
   and the second reviews every risky build; builder and reviewer are different accounts. Both run on the
   subscriptions you already have, with no API key needed.
3. **Nothing lives in a chat.** Every hand-off is a state on GitHub or a file on `main` that anyone can read; a hold
   past its deadline goes to the top of the owner's page.
4. **Each change is tested alone, on its exact version.** The gate tests it in a clean copy, tests `main` alone first
   and counts a red `main` as a wait, not as the task's failure; no two live cards work on the same files.
5. **One task, one pull request, inside its own files.** A build may change only the files its spec names; every
   verdict is tied to one exact version, and a new commit voids it.
6. **It reads your code before it plans.** A program, not a model, builds a code map from one commit and gives each
   agent the slice its task touches; a project with several build tools gets one gate for each, and at set-up each
   gate's tests must pass, then fail on a fault planted on purpose.
7. **A miss seen twice becomes a rule.** A miss seen on two cards becomes a lesson you approve; a task that keeps
   failing is narrowed, tried once by the other family, then parked with a plain choice for you.
8. **You decide in plain words, and agents never land their own work.** Set-up asks only what an owner can answer; the
   status page lists each choice in words, never as a command. The kit refuses an agent's merge: only the checks machine lands, and
   only on your record. Where the kit's protection for main is on, GitHub refuses a hand merge that does not meet it (the
   grade's check, a review of someone else, and on an organisation only the landing account) until you change that
   protection yourself; where it is not on, you can merge by hand, and the card records who merged.

## Where each was met

The incidents behind the challenges above, one line each, as recorded in [the build
ledger](program/BUILD-LEDGER.md), under "Where this build broke the rules it is building".

1. **A pass that was not a pass.** A build landed with its acceptance test failing: the change carried settings that
   load a plug-in which prints a pass and ends the run. Every earlier check had used a stand-in test runner.
2. **Work that had not passed went in with work that had.** A frozen version held, beside the tasks that had passed,
   later tasks with open faults.
3. **Hand-offs lived in chat, and some were lost.** One agent's "ready" messages never reached its reviewer, and sixteen
   fixes sat unreviewed while both sides waited.
4. **Tests proved a helper, not the real path.** A test with hand-built rows, a refusal no code called, and a setting no
   code read all passed.
5. **One branch for every task.** No verdict could land alone, because every task shared one branch.
6. **Parallel agents broke each other's work.** Twenty agents pushing to one branch turned it red four times in two
   hours: two changes that each passed failed together.
7. **What worked on a small project said nothing about a large one.** On a large code base the first try produced a
   record too large to review, a scan that ran for a very long time with no sign of life, checks that could not run the
   project's own tests, and no map for an agent to plan from.
8. **A verdict depended on the machine.** The same commit passed on one agent's machine and failed on another's, because
   a check asked what happened to be installed.
9. **A promise nobody had run.** The documents promised an older Python than any agent used; when someone finally ran
   it, a library call from a later version broke dozens of tests.
10. **The same hole was closed again and again.** Each round listed the bad forms it had found; the next round found
    more, until the list was replaced by one rule that allows the good form.
11. **The guide was written for the builder, not the owner.** It was correct, and it assumed a person at home in a
    terminal answering a long list of technical questions.
12. **Whoever ran the gate stepped round it.** The agent coordinating the build pushed a failing version, and its
    hurried fix to the plan check hid the mistake it was meant to show.

## Built for

- **A new product from a functional spec.** The business document is kept as given, each requirement gets an id by a
  script, and before tasks are cut each requirement names the files it touches with a line copied from each; the plan
  check refuses a file or a line that is not on `main`.
- **A mature code base**, public or private (Kilburn treats them the same), on the JVM, Python or TypeScript, where each
  spec follows the code that exists: its design part names what it changes and follows, and each name is checked against
  the code.
- **A half-built project, adopted without stopping it.** Kilburn watches beside the old process, blocks nothing until
  the cut-over, and takes over landing step by step.
- **A team scaling its agents.** The number of agents follows the work, between a least and a most you set; a team's own
  skills, test runners and servers come in a pack the owner approves.

## Limits

Kilburn is in beta: it is built and tested against stand-ins, has not yet run on a real project and wants testers. Every
check of it so far was made by one model family, so its rule of two families is first met in a real run. What is planned and not built is
[the README's roadmap](../README.md#roadmap-planned-not-built); the limits in full are [the README's project
status](../README.md#project-status).

## See also

- [The README](../README.md): what Kilburn is, how to start and where it stands.
- [How it works](HOW-IT-WORKS.md): every step, who acts and what stops a bad result.
- [The comparison](COMPARISON.md): how Kilburn compares with other tools for running coding agents.
- [The build ledger](program/BUILD-LEDGER.md): the incidents behind the challenges on this page.
