# The runner: the facts it reads and the stages of a card

> **Kilburn**: From functional spec to finished software.

This page gets you what Kilburn's runner reads on each pass and how it moves a card through its stages.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

Each pass (`tick`), the runner lists open issues labelled `factory`. For each one it reads the facts from GitHub,
decides the next stage, runs at most one agent, reads GitHub again to see what changed, and moves the `stage/<x>`
label. Stages that need no agent are passed through in the same tick.

## The facts

| Fact | Where it comes from |
|---|---|
| Stage | The single `stage/<x>` label (none = intake; two = a problem for a person). |
| Card | The issue body: `## Goal` and `## Acceptance`, both required. HTML comments are ignored. Card #n is task `n`. Only a heading `## Goal` or `## Acceptance` counts (capitals do not matter), in the body or in a reply by a person with write access; text under another heading does not. A card keeps its counters (fails and rounds) because they are kept on the card itself; a task cut anew gets a new card and starts with none. |
| Risky | Any label in `risk_labels`. |
| Spec landed | `docs/tasks/<n>/task.json` is on main (read with git after a fetch). |
| Spec pull request | The newest pull request on `task/<n>.s`, body with exactly one line `Task: <n>.s`. Opened by the builder account. |
| Build pull request | The newest pull request on `task/<n>`, body with exactly one line `Task: <n>` (and `Part of #<n>`, not `Closes`: the runner closes the card itself at done). Opened by the builder account. |
| Checks | Check runs and commit statuses on the active pull request's exact head (the spec pull request until the spec lands, then the build pull request). In `merge_mode: job` the merge job's `factory/grader` is always required and counts from the merger account (a refusal of only the pull request's `Task:` line or branch is not a failed head: fix the body and it is graded again). Its `factory/review` and `factory/merge` are not checks; `factory/review` tells the runner which reviews the risk table still needs, in a code at its start (`need=one,two,owner`) that survives GitHub's 140-character cut. |
| Reviews | The latest approve or request-changes review per account, on the exact head commit only. |
| Merge | `merged_by` on the pull request: a person, or the merge account in `merge_mode: job`. |
| Needed reviews | Computed as the merge job does: the card's risk labels, the manifest's `risk`, `spec` for a spec pull request, and what the merge job's `factory/review` code says is missing (which also covers `risk_paths`). `two` adds `reviewer2`; `owner` hands the pull request to a person to approve. A card risk label the manifest drops stops the card. |
| Counters | `fails`, `rounds` (build side), `spec_fails`, `spec_rounds` (spec side) and `more`, `spec_more` (added by the owner's "more effort" choice) in one hidden comment the runner keeps on the issue. Comments by anyone else are ignored. |

## The stages

| Stage | Moves on when | Runs |
|---|---|---|
| intake | Goal and Acceptance are filled in (otherwise a person is asked) | – |
| spec | The spec task landed: its manifest is on main. Until then its pull request goes through the gates, a GitHub review and a merge like any pull request | spec writer (secondary model, builder account) in a worktree of `task/<n>.s`, or spec reviewer (primary model, reviewer account) |
| build | An open, non-draft pull request from the builder account exists on `task/<n>` with a new head | for a normal build of a task with paths (`readback` on), first a read-only read-back run (the building side's model, as the reviewer account) whose lines are checked against `main` and the code map; then the builder (secondary model) in a worktree of `task/<n>` |
| gate | Every required check passed on the head; a failure sends it back to build | – (the runner posts `factory/scan`, and `factory/test`: in person mode the merge job's own grade of the head, run by the runner; in job mode it defers to `factory/grader`) |
| review | Every needed reviewer approved the head; a change request that names a blocker sends it back to build (one that names none is asked once more, then goes to the owner to accept or drop) | reviewer, then `reviewer2` for risky cards (primary model) |
| human | `merge_mode: person`: a person merges (the spec pull request, then the build pull request), or in either mode an owner approves when the risk table asks one. If the head or its checks change after approval it goes back to gate. In `merge_mode: job` the card waits in its stage and the merge job lands it. | – |
| done | The runner closes the issue. | – |

A spec review applies according to `spec_review`: `always`, `risk` (risky cards only) or `never`; in
`merge_mode: job` it always applies, since branch protection there needs one approval on every pull request. The
spec pull request must land `docs/tasks/<n>/task.json`, `contract.md` and acceptance tests that fail before the build: the merge
job refuses it otherwise. The build pull request may change only the manifest's `paths`. Risky cards need
`reviewer2` for both the spec and the code; without a `reviewer2` account they go to a person.

## When it stops for a person

- The card is missing its Goal or Acceptance, or has two stage labels.
- A side (spec or build) used its three attempts, or its three review rounds. The planning side then cuts the task
  narrower once (a landed re-cut gives fresh attempts and keeps the review rounds already used, so a card is judged
  four times at most with the default three rounds), the other model family tries once, and the card is parked with one comment that names three choices
  in words: drop it for now, accept a simpler version or allow more effort (once per card). A choice that is no longer
  allowed is not offered. The owner answers by pressing the button on the status page; `factory release-card 12 --choice drop` (the card's number) is for a project with no page.
- A failure that is not the task's fault (a usage limit, a lost sign-in, a lost network) is a wait: it uses no attempt,
  is shown with its reason and a retry time, and parks the card with the choices retry and drop only after the wait
  deadline in the settings.
- A review asked twice names no blocker: the owner accepts it or drops the card, and the review's remarks go on one follow-up card.
- With `goal_replans_max` set, the cards of one goal (a task and the tasks that `replace` it) have failed more often than it allows: no new card opens for the goal, and the page asks you to allow one more try or drop the goal for good.
- The pull request on the card branch was opened by an account other than the builder, or closed without merging.
- The pull request was merged by an agent account.
- Approval: with `owner_approval: every` (the default) nothing lands without the owner's approval of the exact version,
  given as a record on the status page; an agent's review or approval never counts as the owner's. By records the owner
  is whoever signs in to approve (a name in `owners`, not necessarily a GitHub login), and every record is marked
  signed, sandboxed or practice, by how well the agents are kept from the approval folder (`mode`).

The runner comments on the issue each time it hands a card to a person, saying what happened, what it means and what
to do next.

## Halts, and one runner per project

**Halts live on GitHub.** There are two halts: the team halt (a safety block: no agent starts) and the landing halt
(main was not what was checked: nothing lands). Each is a mark on the page issue, written by the runner's or the
machine's account; a mark from any other account, an agent's included, is never believed. The files `.factory/halt`
and `.factory/merge-halt` are a copy on the computer. Before anything starts or lands, the runner and the checks
machine make the two agree: a mark with no file writes the file back, so a wiped computer or a fresh clone stays
halted, and a file with no mark writes the mark. The runner asks at the start of each tick and again right before it
starts each agent, so a halt raised between the two still stops the start. If the page issue cannot be read, nothing
starts: "The factory cannot read its halts or its runner mark on GitHub (…). It starts nothing until it can, so no
halt is ever missed. Check the token and the page issue; it goes on by itself once GitHub answers."

The owner lifts a halt with its button on the status page, or with `factory resume` (the team halt) or
`factory merge-job --clear` (the landing halt). The file goes first, then a second mark that names the halt it lifts,
so a lifted halt stays lifted after a wipe. When GitHub cannot be reached the command says: "GitHub could not be read,
so its mark of the halt stands and the halt comes back at the next tick".

**One runner per project.** The runner claims the project with its own mark on the page issue: its computer's short
name and an id kept in `.factory/runner-id` in its clone. It writes the mark at the start of each tick and again right
before each agent starts, then reads it back; of two runners that start together, the one whose mark was written last
holds the project. A runner started from another clone starts nothing while that mark is fresh, by GitHub's own time
on the comment, not by the clock of the computer that wrote it. Fresh means younger than an agent's time limit
(`agent_timeout_minutes`) plus two runner intervals (`runner_interval_seconds`). It says: "Another runner, or this one
before its local state was lost, holds this project (*computer*, last seen *how long ago*). Two runners would work the
same cards twice, so this one starts nothing. If it is gone, this one starts by itself from *HH:MM on DD Mon* on; or
take over now from your own terminal with `factory takeover`." That time is the mark's last write, by GitHub's clock,
plus that limit. A runner that stopped cleanly, or a single pass that returned, frees its mark, so the next start is
not refused, even from a clone whose local state was lost in between. `factory takeover` frees the mark at once and
prints "takeover: the runner mark is free; a runner started now holds the project, and the old one stops": the old
runner starts nothing at its next tick.

**Which of the two is in force.** The runner first tries a claim on a ref of the project's own repository,
`refs/factory/runner`: created only where it does not exist, and renewed, freed or taken over only as a fast-forward of
the value it saw, so git itself lets exactly one of two runners that start at the same moment win, and a runner that
was taken over finds its next renewal refused and starts nothing. The claim is a commit with an empty tree whose
message holds the runner's id and the time and nothing else: no file of the project and no computer's name goes up with
it. A claim is stale when this runner has watched it stand unchanged for the whole period above, by its own clock; the
time written in the claim is used only in the words, so a computer whose clock is wrong, or anyone who dates the claim
far ahead, does not hold the project off. A runner started afresh for each pass learns the silence from a small file in the git folder (`factory-claim-seen`) that holds the tip it first saw on this computer and when; a file that is missing, unreadable, names another tip or holds a time in the future starts the watch from now.

What makes the runner fall back to the mark: the push of that ref is refused, by a rule or a hook on the repository, or
by a token that may not create refs outside branches. It then says once, on its error output, "GitHub did not take the
claim on refs/factory/runner; the project is held by a mark on the page issue instead", and the mark above is what
holds. The mark is written in either case, so a runner of an older version still sees it. In practice mode, whoever
holds a token that can push to the repository can plant the claim, which holds the runner off until it has watched it
stand for the period above, or refuse the ref, which makes the runner fall back. Whether GitHub's branch rules or
rulesets cover `refs/factory/*` has not yet been shown on a real repository (it is an item of the real-run list).

Three limits of the mark. Two runners that start at the same moment can each read the mark before the other writes it,
so each may start one agent; the overlap ends when the first renews its hold before its next agent, so it is at most
one agent each (with the claim in force, one of them is refused). A tick whose gap between two agent starts is longer than that limit can let the mark go stale, and a second
runner may then start. A project with no page issue has no mark, so nothing stops a second runner there.

The tests that hold each point are in `tests/test_halts_survive.py`.

## What the owner asks for while it runs

At each pass the runner also reads the owner's standing orders. Each one is an owner's record in the same approvals
store as every other decision, so it is signed and believed in the same way. They are `factory pause` (no agent starts on
a card, a role, a side or anywhere), `factory first` (a card takes the next free place), `factory other` (a card's next run
goes to the other family's model, if the settings allow it), `factory pace` (ask for more or fewer agents at a time, for
some hours) and `factory takeover`. `factory resume` ends a pause, an order or a halt. The commands are in
[COMMANDS.md](COMMANDS.md); `factory roster` says who runs now and which of these are in force.

A standing order only adds a hold, an order or a side to what the pass already does. It starts nothing the flow did not
decide to run, and it never reaches a gate, a check, an approval or a card's own rule. A pace is a number to ask for:
what the computer holds right now, the places kept for reviews and a model that has hit its usage limit still decide how
many agents run. With every record gone the pass behaves as if none had been made.

Leave the factory's own sessions alone. Each agent the runner starts works in a folder under `.factory/work/` of the
project, and your model tool may list that run among your chats. Do not open one, continue it or answer in it: the
runner owns it, and anything you type there is not an approval and is not read.

## The machine and the page

`factory machine --once` is one pass of the checks machine: it fetches, tests `main` alone once per version (a red
`main` is "not run: main red", never a failed attempt), grades each open change on its exact version in a clean
copy, lands what is approved, refreshes the status page and stops. `factory page` writes that page: what waits for the
owner first, each with its exact version, then what is in progress, what waits and why, and what landed. Every number
on it is computed from GitHub and `main`; nothing is typed by hand.

Each change is graded in a work folder of its own. A change may not leave in it a link that leads out of the folder,
or anything that is not a file, a folder or a link (a pipe, a socket, a device file); the job is refused and the change
shows "a link that leaves the work folder: *path*: that is not a build, it is refused" or "a file that is not a file:
*path*: …". A file the kit itself reads or writes there must also be a file of its own, not a second name (a hard
link) for a file elsewhere: "the work folder holds a file that is not a file of its own: *path*". A link on `main`
itself that leads out of the project refuses every change, in `main`'s own words ([bringing an existing
project](EXISTING-PROJECTS.md#7-the-first-week)). The steps in their agreed numbers, with the tests
behind each, are in [FLOW.md](FLOW.md).

## Accounts, models and authority

Authority comes from GitHub accounts, not from model names. Each role runs its model's command with `GH_TOKEN` set
to its account's token, and git pushes go through `gh` with the same token, so GitHub records who did what. Model
families are a settings check: by default the primary (reviewing) family must differ from the secondary
(building) one, so a model never approves its own family's work. `doctor` proves each token belongs to the account
the settings name.

The family of a review is written in the review's own first line (`Factory review: <role> family=<family>`): one
function builds that line, and the prompt dictates it, the pre-tool hook holds the agent to it and the relay writes it. What the
merge job counts for the two-family rule is not that line but the family on the runner's own line for the review
(`Factory: guarded review <id> by <account> on <head> family=<family>`), which the runner reads from the relay's record
of the review; a review whose line names no family counts for no family. So the two-family rule needs nothing shared
between the runner's computer and the checks machine but GitHub. Whoever holds a reviewer account's token can still
write a review by hand in any mode, but it carries no family on the runner's line.

## The kit's git

The kit runs git with its own settings: it does not read the computer-wide or user-wide git settings
(`GIT_CONFIG_GLOBAL` points at the kit's own, and the system file is ignored), and the commands that reach GitHub sign
in through `gh` (`gh auth git-credential`), the sign-in the documents name. A sign-in that does not work is said in
plain words.

A change's own commands run in a work tree that shares the project's git folder. If one of them changes what steers
the repository's git (a setting that can run a program or redirect what git reads, a hook, a replace ref, an info
file), the job is refused and the next one waits: "a command of this change changed what steers this repository's git
(…): that is not a build, it is refused; undo it (`git config --unset <setting>`, `git replace -d <ref>`, the hook or
info file) or accept it as yours with `factory resume`". After `factory resume` the runner says "accepted: what a
change altered in this repository's git is now as you want it". In practice mode a change's own command can erase
this record. `doctor` names each such thing it finds, with the command that clears it, and says whether
`FACTORY_GRADE_WRAPPER` mounts the work folder only, never the project or its `.git`.

## Prompts

Each agent gets the issue text and one finishing instruction: the spec writer commits the manifest, contract and
failing acceptance tests, pushes `task/<n>.s` and opens a pull request whose body is `Task: <n>.s`; the builder pushes
`task/<n>` and opens a pull request whose body is `Task: <n>` and `Part of #<n>`; each reviewer submits one GitHub review bound to the
exact head it read (`gh api .../reviews -f commit_id=<head>`), so a commit pushed meanwhile is not approved. A
draft pull request counts as a failed attempt. Every approval is a GitHub review, never a comment. Run logs go to `.factory/runs/<issue>/` (ignored by git).
