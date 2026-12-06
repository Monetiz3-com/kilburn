---
name: factory-flow-evidence
description: Prove work with results anyone can rerun, never with paperwork. Read at the start of every job.
---

# Proof, not paperwork
Every `factory` command here is run as `python3 $KIT/scripts/factory.py COMMAND`, in the project's path (go there with `cd` first); `$KIT` is the kit's folder.
Inside an agent's run the guard runs no command named by a variable: run `echo $KIT` once and write the folder it prints out in full.

## When

Read this at every step, whatever your job. It applies whenever you claim something works, report a status or judge someone else's claim. You start from the card, the spec and the results on
the exact version.

## Do

1. Prove a claim with a result: the command, the exact version it ran on, and what it printed. Anyone must be able to run it again and get the same answer.
2. Read every result as passed, failed or not run. A missing result is a failure, never a pass. A usage limit or lost sign-in is a wait, not an attempt.
3. Tie each result to one exact version. When the version changes, the old result no longer counts.
4. Count a case only through the real path: the product run from outside, by command line, web request or browser. Say which results were scripted, which used a real model and which ran on a
   hosted service.
5. Done means merged with tests passing. If a task also needs a paid or outside service to be proven live, report that as a second, separate state. A change can be merged and still not work
   on staging.
6. Leave status to the script that computes it from main and from the checks (`factory page`). Do not type a status by hand. An approval is a record for one exact version, not words in a
   chat.
7. Keep pull request text short: what changed, the commands run with their results, and any deviation with its reason.

## Never

- Write a new process document, register, ledger, receipt, hash chain or provenance note.
- Call something passed because nothing failed, a check was skipped or the result is missing.
- Count a case passed by disabling a safeguard or calling the builder's code from a test shortcut.
- Take an agent's words about its own work as proof. Only the results count.

## Done when

- Every claim you made points to a command and the exact version it ran on.
- Every result you report reads passed, failed or not run, and none is missing without saying not run.
- You added no new process document or register, and no status you typed by hand.

## If stuck

If you cannot produce a result, report it as not run and say what is missing: a tool, an account, a key, a test. Do not write prose in its place. Follow the ladder: three attempts (waits are
not attempts), then the primary side re-cuts the task, then the other model family tries once, then the task is parked and the owner gets a plain choice.

## Why

- The owner asked for this because agents produced paperwork instead of working software.
- Half of one plan's rows in an earlier project were paperwork that moved nothing forward.
- A status page typed by hand was 18 merges behind main.
- A case was nearly counted as passed after its safeguards were disabled.
- Receipts and hashes proved only that text existed. A rerun proves the software works. The chat never runs the owner's commands: it prints the exact line for the owner and waits.
