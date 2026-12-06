---
name: factory-flow-spec
description: Write the one-page spec for one task, with tests that fail by running. Use when you write the spec for a card.
---

# Write the spec

## When

Step 2. You are the secondary side writing the spec, or the primary side re-cutting of a task that failed three builds (then you may only narrow the task). You start from one task card and
today's main. You write a spec pull request and stop.

## Do

1. Read the card, the requirements it names, and the spec section of .factory/lessons.md on main. Check out today's main and work from it, not from a commit named in the card.
2. Find the existing pattern the builder should copy. Name its file and line. Do not invent a new pattern.
   If reuse is the claim, find a second use of the pattern on main and a case at its edge.
   Start from the code map in your prompt (files, symbols, tests), not from re-reading folders.
3. List the files to change, and nothing else. Add the files that will hold the new tests.
3a. If the task changes a file on main, fill the design part of contract.md: a section `Design` with five lists and nothing else, one name per line as `- <path>` or `- <path>::<symbol>`
   (`- none` for nothing): Changes (what exists and will change), Adds (what is new), Follows (the code to copy, step 2), Data (what changes shape),
   Tests (where its tests live). At most ten to a list; Changes and Follows must be on main (in the code map), Adds names what is new.
4. Write the acceptance in this form: "When <event>, the system shall <result>." On code that exists, add "The system shall continue to <behaviour>."
   Put the lines under `## Acceptance` in contract.md, one `- ` line each; each names what decides it: a test, a command in backticks or `check: <name>`.
5. Write the tests first. Each drives the product from outside: the command line, HTTP or a browser. Do not import the builder's code.
6. Run each new test on main. Each must fail by running and returning a wrong result. A load error or import error is not a failure.
7. Give the one command that proves the task. Add a boundary: no test deleted or weakened.
8. Add "Not building" (what is left for later) and "Must not" (what must stay untouched). A landed acceptance test is never edited. A re-cut retires one of its own task's by deleting it and
   naming its path under `retires` in task.json. Size the spec to the risk: short if plain, full for sign-in, secrets, money, data, deploy or public interfaces. A risky task (one with risk
   labels in task.json) fills three sections of contract.md: Who can use it, What could go wrong, How it is undone. The merge job refuses a risky spec that leaves one empty.
8a. If old and new versions of the task run at the same time (a rolling deploy, a queue, a migration), then in the risky sections `What could go wrong` names the old and the new code that
   reads or changes stored data, the workers, the queued message formats and the stored data itself, and `How it is undone` names the rollback window the project supports and the
   project check that shows each step worked. If the task changes stored data, set `"data_change": true` in task.json: the release then does not roll back by itself.
8b. For a remediation (a fix of something already wrong), the contract lists every entry point and every place the output goes (API, worker, retry, diagnostic, copies) and what happens to output that
   already exists. A place you cannot find is written as an open item, never as covered.
9. Open the spec pull request with the failing output pasted in. Do not build the feature. Stop.

## Never

- Write a test that imports the builder's code or reaches inside it. Such a test can be made to pass without checking anything.
- Name a file, test or line you have not opened on main.
- Say "make it robust" or "as needed". Name the result a machine can decide.
- Approve your own spec or ask the owner anything. A check and an approval come from others.

## Done when

- A pull request holds one spec of one page, with the six parts: what to do, pattern, files, proving command, not building, must not. It names its task and the requirement ids it serves.
- Every acceptance line has a test, and each new test fails on main by running, with the output in the pull request.
- The task's `accept` command runs every test you add and fails now; the grade runs it with each test swapped for a passing one and refuses `true` or a command that skips one.
- Every file and line named, and every name under Changes and Follows, exists on main, and the design part is well formed. A risky task's contract fills all three risky sections.

## If stuck

Ask what is missing: a fact in the card, a pattern to copy, a way to drive the product from outside. Put it in the pull request as a question. After three sends back, the primary side
decides.

## Why

- A spec pinned to a commit not on the branch, naming files that did not exist, could not be run at all. So write against today's main.
- A test that imports the builder's code can be made to pass without checking anything. So drive the product from outside.
- A test that failed only on a load error looked red, then passed for the wrong reason. So it must fail by running.
- Reading one task once took 5,200 lines. So one page, with the pattern named by file and line. The chat never runs the owner's commands: it prints the exact line for the owner and waits.
