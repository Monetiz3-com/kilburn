# Build wave 8: one engine, the whole walk, the documents

This is a plan, as of 25 November 2026, for wave 8 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

The same rules as [wave 2](BUILD-W2.md): test first, standard library only, every subprocess through `common.run`,
fail closed, settings that judge a change read from main, one change note, all three checks clean before the commit. A
task may be adjusted when the wave before it lands; the coordinator edits this file, not the builder.

## T31. One engine

- **Why:** the kit carries a second way of running work that the agreed process does not use. Code nobody runs still
  has to be read, tested and kept safe.
- **What:** list every module under `scripts/sfk/` with whether a command of the agreed process reaches it. Remove
  each module that none reaches, with its commands, tests and documents, one module to a commit. The merge train
  stays: a project in the middle of adoption lands through it. Report the line count before and after.
- **Where:** `scripts/sfk/`, `scripts/factory.py`, `tests/`, `docs/`.
- **Done when:** the full suite passes after each removal; no command of the agreed process is lost (the test of T32
  passes unchanged); the report lists what went and why.
- **Not building:** rewrites of what stays. Before starting, send the coordinator the list and wait for a yes.

## T32. The whole walk, as a test and as a demonstration

- **Why:** each step has its own tests; nothing yet shows a project going through all of them in order.
- **What:** one test that takes a small new project from set-up answers through the plan and its approval, the queue,
  spec, spec check, build, gate, build check, the owner's record, landing, the page, staging, promotion and a lesson,
  on the stand-in for GitHub with scripted agents; and a second that adopts a half-built project and lands one task in
  observe mode beside its old checks. `factory demo` runs the first as a walk a person can watch, printing each step
  in plain words, with no network and no model.
- **Where:** `tests/test_end_to_end.py`, a small `scripts/sfk/demo.py`.
- **Done when:** removing any one step's code makes the test fail at that step by name; `factory demo` ends with every
  step marked done and exits non-zero if one is not.
- **Not building:** a run with real model tools (that needs the owner's computer).

## T33. The documents

- **Why:** the documents describe a process the code no longer follows.
- **What:** the README (what it is, who it is for, install, the first project in a few lines, what is proven and what
  is not); `docs/FLOW.md` with the steps in their agreed numbers, each linked to the test that proves it;
  `docs/QUICKSTART.md` for an owner who does not write code; `docs/HOW_IT_WORKS.md` cut to what is true. The Master
  PRD's "Built today" column is filled by a script from the tests, and a test fails when the column and the tests
  disagree.
- **Where:** `README.md`, `docs/`, `scripts/sfk/tasks.py` or `plan.py` for the column.
- **Done when:** every step in `docs/FLOW.md` names a test that exists; no document mentions a removed command; the
  column check fails on a deliberate mismatch.
- **Not building:** a website.
