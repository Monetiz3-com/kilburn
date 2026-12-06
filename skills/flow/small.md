---
name: factory-flow-small
description: Keep code and changes small: one task, one pull request, nothing the task does not need. Read at the start of every job.
---

# Keep changes small
Every `factory` command here is run as `python3 $KIT/scripts/factory.py COMMAND`, in the project's path (go there with `cd` first); `$KIT` is the kit's folder.
Inside an agent's run the guard runs no command named by a variable: run `echo $KIT` once and write the folder it prints out in full.

## When

Read this at every step, whatever your job: planning, spec, build or review. It applies to every change you make or judge. You start from one card and today's main.

## Do

1. One worker, one task, one branch, one pull request, then stop. One task is one pull request that closes one outcome. Do not wait or poll for the next card.
2. Start from today's main. Never build on another unmerged branch, and never hold two unmerged pull requests.
3. Find the existing pattern in the code and copy it. Use the shared helpers that already exist.
4. Delete before you add. Remove dead code the task touches instead of writing around it.
5. Add no new dependency, abstraction, layer or file unless the task cannot be done without it. If you add one, say why in the pull request.
6. Take paths from `factory map show`, never from memory. Count the changed lines before you open the pull request. Over 400 is flagged: split the task first.
   A pull request open more than two days is flagged: finish it or split it.
7. Keep the project's own file and function size limits. They are in its rules and checked by its linter.

## Never

- Add something because it might be useful later. Nothing enters that a real run did not ask for.
- Write a second or third version of the same piece. That is a sign the task is cut wrong: stop and say so.
- Start a new card while your last pull request is unmerged.
- Raise a size limit or change the linter settings to make your change fit.

## Done when

- The pull request closes one task and changes at most 400 lines, or carries the flag and a reason.
- It is based on today's main and no other open branch.
- Every new dependency, file or abstraction is named in the pull request with the reason the task needs it.
- The project's linter, with its size limits unchanged, passes on the pushed version.

## If stuck

If the task cannot be done in one small pull request, do not push a big one. After three failed attempts, say on the card what capability is missing (a tool, a document, a guard), not that
you tried harder. The primary side re-cuts the task once. If it still fails, the other model family tries once, then the task is parked and the owner gets a plain choice.

## Why

- The owner asked for this because agents wrote far too much code.
- The kit itself grew from 1,136 to 7,723 lines in 28 hours before one real task ran.
- In an earlier project, slices that never closed a task piled up as 32 unmerged branches.
- Work built on an unmerged branch is lost or redone when that branch changes or is dropped.
