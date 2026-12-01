### Added
- A plan is a pull request of its own kind (id `<n>.p`, branch `task/<n>.p`) and a lessons change another (`<n>.l`).
  The merge job lets a plan change only `plan_paths` (default `docs/plan/**` and the Master PRD) and a lessons change
  only `.factory/lessons.md`. The plan's grade is `plan check` on the composed tree, each problem with its file and
  line; the lessons grade is the cap (`lessons_max_lines`, so line 101 is refused) and the agreed form. Each lands only
  with a clean check by the `plan_checker` role (the other model family, the reviewer account, marker
  `Factory check: plan_checker`) and the owner's approval of the exact version, whatever `owner_approval` says.
- The queue opens nothing while `plan check` reports a problem on main, once the project has a requirement or a Master
  PRD there: an unfilled template never becomes a card. A wave file on a branch opens no card: the queue reads main.

The flow side: `factory plan open` (and `plan open-lessons`) commits the changed plan or lessons files on `task/<n>.p`
(or `.l`), opens the pull request and a card labelled `plan` (or `lessons`). The runner's step treats that card as a
plan card: the `plan_checker` reads each new version once, a run on a version it already read counts as a failed
attempt (the ordinary ladder, ending at a person), a grade that failed or changes asked for wait for the plan to
change with no run, and a clean version waits for the owner's approval. On an existing project the plan pull request
adds one line at the top of each old status document pointing to the page; the merge job accepts nothing else in
those documents.

Round 3: "no change" is judged by the files (the head's tree from GitHub), not the commit. A new commit whose files equal
the ones the checker already read is a failed attempt and runs nothing; the checker never runs twice on the same files
once it has asked its questions. While the checker has questions the card waits for the owner on the page ("the plan
checker has questions", the round count and a link). After six checked rounds the owner is offered a plain choice: keep
going (`more`: six more rounds), accept the plan as it stands (`accept`: the exact version still needs the owner's
approval) or drop it. `flow.side_of` is now `flow.task_side`.

The owner's record value `accept` (valid for plan items only, `plan/<pull request number>`) lets a plan land with the
plan checker's questions open: the merge job reads the plan and lessons pull request items by that name, waives the
checker's approval for that exact head and still needs the owner's approval and a clean `plan check`. The status and a
comment on the pull request say "accepted by the owner with N checker questions open".

The number of checked rounds before the owner is offered the choice is the setting `plan_rounds_notice` (default 6).
An `accept` record for an older head of the pull request does not count.

`accept` is offered, and accepted by `release-card --choice accept`, only when `approval_source` is `records`: under
`review` the merge job cannot tell an accepted plan, so the park comment does not list it and the command is refused
with the reason. `flow.allowed_choices(state, cfg)` is the one place that decides.
