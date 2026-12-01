# Learnings L41–L52, L54–L60

What the first project taught (22 Nov 2026). L01–L40 are in `extras/legacy/`.

This page is documentation. It is not a backlog: a learning becomes a kit feature only when a real factory run
(the first real project, five real issues) shows the failure, as `docs/DESIGN.md` orders. Checks that fit one project's stack belong
in that project's own test suite, not in a kit other teams adopt.

A learning is **covered** only where a kit check enforces it, and the reading is the kit's CI on main. This page
records no test results, hashes or timestamps.

| Id | Learning | Where it stands |
|---|---|---|
| L41 | **Executable closure.** Every gap gets an acceptance case first, failing, in main CI; status comes only from case results. | Covered in part by the merge job: a spec's new acceptance test must fail first (and run to a verdict), every landed task's `accept` reruns on each merge, and "landed" comes only from `Task:` trailers on main. An expected-fail marker in the project's own CI is deferred to phase 6. |
| L42 | **Reachable at runtime.** Flag a class or factory that only tests construct. | Project suite. It depends on the project's language and layout (it needs the project's own compiler), so it is not a kit check. |
| L43 | **Deploy parity.** A test fails when a variable the service needs at startup is missing from the deploy templates. | Project suite. It reads the project's own deploy templates and schema; a generic parser misses schema-declared variables. |
| L44 | **Size and age caps.** Alarm on an old branch or a PR over 400 lines; large work lands as switched-off slices. | Covered in part by `health`: an open PR older than 2 days or over 400 changed lines, a custody ref with no PR and no disposition after 24 h, and 2 days without a merge all fail. Landing large work as switched-off slices is practice, not checked. |
| L45 | **Decision deadline.** A blocking design choice is due the same day, with a default that applies if no ruling comes. | Covered in part by `health`: an open `decision` issue older than 24 h, or with no `Default:` line, fails. Applying the default is done by a person. |
| L46 | **Test intent review.** When direction changes, rewrite the tests that pin the old behaviour in the same PR. | Reviewer practice. Deferred until a phase-6 run shows it. |
| L47 | **Hygiene caps.** CI-only PRs close after their run; merged branches are pruned. | Covered in part by `health`, which detects but does not clean up: open PRs marked never-merge or CI-only in title or label, stale drafts, and a branch still on the remote 7 days after its latest merge into main (unless disposed or with an open PR). Closing and pruning are done by a person; budgets for spec size and posts are deferred. |
| L48 | **Routing continuity.** Messages survive a stopped agent that routes them. | Outside the kit: the runner keeps its state on GitHub and needs no routing agent. |
| L49 | **Independent code audit.** Claims are checked against code, not prose. | Covered in part: an approval counts only as a GitHub review of the exact head by a configured account other than the author. |
| L50 | **Migration numbers in landing order.** | Project suite (depends on the project's migration tool). |
| L51 | **Per-file tallies.** Shared counts live one entry per file, summed on read. | Project practice. Deferred until a phase-6 run shows it. |
| L52 | **Fail-closed writes.** A store refuses at write time a record its reader would refuse. | Project practice. Deferred until a phase-6 run shows it. |
| L54 | **Evidence anyone can open.** Evidence is a repo path at a commit, a CI run or a PR URL; never a file on one machine. | Covered in part: the merge job and the runner refuse a PR body citing a home, temporary or `~/` path or a file link, and the scan fails a change adding one to a `.md`, `.rst` or `.txt` file. Comments and chat posts are not checked. |
| L55 | **Proof is a run anyone can repeat, not matching hashes.** No receipts, hash chains or provenance preambles; the head's commits and checks are the record. | Agent prompts say so and reviewers judge the diff, tests and checks, not the PR body; nothing measures receipt size. |
| L56 | **Measure the bottleneck before adding capacity.** A third reviewer was asked for while grades came back within minutes; the real wait was CI and merge-up cycles. | Not covered. Candidate: `health` reports each stage's wait (CI, grade, merge-up) per PR from GitHub timestamps. |
| L57 | **The acceptance pin moves with the code.** A PR that changes behaviour an acceptance test pins updates that pin in the same PR; one that did not broke main's pin and cost an extra CI run and review. | Covered in part: the merge job reruns every landed `accept` on the PR head. Candidate: the runner runs the acceptance suite on the head before asking for a review. |
| L58 | **Merge train.** Ready PRs with no file overlap land together on one CI run, split on failure, instead of each landing forcing every other PR to merge up again. | Not covered. Candidate for the merge job (batching is also listed under Scale in `docs/DESIGN.md`). |
| L59 | **WIP limit.** At most 3 unlanded PRs per builder; nine builders with about 30 open PRs landed no acceptance case. | Not covered. Candidate: `next` refuses a claim, and `health` fails, when an account holds more than `wip_limit` open PRs. |
| L60 | **Order by outcome without blocking.** Landing follows the acceptance cases, but a ready PR with no overlap lands alongside instead of waiting its turn. | Not covered. Pairs with L58. |
