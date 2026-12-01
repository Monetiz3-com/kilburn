# Design target: v0.4

This is a record of 22 November 2026, the day the v0.4 design target was adopted; it is kept for its decisions.

> **Read this first.** This file is the design record of the v0.4 target, written before the build plan. Parts of it were never built and some were removed (the coordination store's commands, the store runner and the
> Postgres backend). What is built, step by step, with the tests that prove it, is
> [FLOW.md](FLOW.md); what only a real run can show is the page [REAL-RUN.md](REAL-RUN.md).
> A *phase* below is a stage of the build plan in `docs/plan/`: 0 the first repairs, 1 the store, 2 the merge job, 3 the
> flow, 4 the guard, 5 the clean-up and the documents for outsiders, 6 the first real project (five real issues, then
> publishing the record).

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

Status: adopted on 22 Nov 2026 as the target for v0.4, built on top of v0.3. Conflicts are resolved on an
open-source basis: defaults are what an outside team can adopt with one model and one GitHub organization, and a
project's stricter process (such as the first project's) is a named profile, not the default. Nothing in the "open" rows below is
built or measured yet. Line counts, defaults and caps are starting values.

Source: an external design review of the kit (22 Nov 2026), which compared it with the multi-agent run described
in Anthropic's post "Safely scaling multi-agent teams with Claude Fable 5.2" (9 Nov 2026). That review read the
older main (36269ec). This document re-bases it on v0.3: what v0.3 already does is marked, and where the review
conflicts with a standing owner decision the resolution is stated.

## Goal

G1. An owner files issues, and the factory lands tested changes on main, reviewed where the risk table asks, with
no person relaying work between agents. Reached when the first project lands five real issues end to end with no
typed evidence and no direct push to main.

## Principles

1. **Coordination is not authority.** The shared store says who is doing what. Nothing merges or deploys on its
   word, so it may be wrong or forged without harm.
2. **Read evidence, never accept it as an argument.** CI results, reviews and merge state come from git and GitHub,
   never from a file or flag the caller supplies. (v0.3 already works this way.) Evidence a person cites is a repo
   file at a commit or a GitHub check, never a file on one machine: the merge job, the runner and the scan refuse
   local paths in PR bodies and added prose. No receipts or hash files: the head's checks are the record.
3. **Fix the merge rules, free the route.** What must be true to merge is fixed; how work is organized is not.
4. **Review the tests, grade the code.** Review effort goes to the spec and its acceptance tests; code is judged by
   those tests, with extra review by risk.
5. **Pull, do not relay.** A free builder takes the next task itself.
6. **Split where the work is hard,** inside the parent's paths, with caps.
7. **Enforce outside the agent:** in the merge job, branch protection or a tool-call hook. A rule only a skill
   states is advice.
8. **Everything that matters survives in git.** Task rules, landed work and the PRD table rebuild from main.
9. **Small core.** Python standard library only; the default install needs no server.
10. **Assume any agent may be misaligned.** Controls are designed for an agent that tries to get around them, not
    only for honest mistakes, and for text an outsider wrote (issues, PR bodies, documents) that tries to steer it.
11. **No single safety layer suffices.** Containment, real-time checks and offline review each catch what the
    others miss; every control below names its layer, its task and its test.

## Decisions

| Id | Decision | Resolution against standing decisions |
|---|---|---|
| D1 | Coordination and authority are separate; the store is never an input to merging. | Adopted. |
| D2 | SQLite is the default store; Postgres optional behind the same interface. | SQLite adopted; the Postgres option was removed. |
| D3 | Done is the acceptance tests passing on main, run by the merge job. | Adopted. |
| D4 | Every spec and its tests are reviewed; code review is added by the risk table. | Adopted. |
| D5 | Authority comes from GitHub accounts and branch protection, never a flag or file. | Adopted (v0.3 core already). |
| D6 | Builders claim work atomically and pull it; no role hands work out to the others. | Adopted. Admissions, relays and ledgers are not part of the kit. The first project keeps its current admission process only until the merge job is proven there, then switches. |
| D7 | Any builder may split a task inside its parent's paths; new scope goes through intake. | Adopted. |
| D8 | An agent may park a task, never drop it; only a person drops one. | Adopted. |
| D9 | Two model families. | **Optional by default; a first-class profile.** The default works with one model family and a separate reviewer account, so any team can adopt it. The `cross-family` profile (`require_two_families: true`) enforces the route: the secondary family writes specs and builds; the primary family reviews every spec and the code; no family approves its own work. The first project runs the `cross-family` profile with `spec_review: always`, so its flow does not change. |
| D10 | The 17 stages, typed verdicts, admission records and ledger machinery leave the core. | Adopted. v0.3 already moved them to `extras/legacy`; they are deleted in phase 5. |
| D11 | The proof project is the first real project. | Adopted; it needs machine accounts and the owner's yes. |
| D12 | Who merges. | The merge job (`merge_mode: job`) once `doctor` reports branch protection and the merge credential; until then `person` (v0.3 behaviour), and the status page says so. Owner-class labels always need an owner approval. |
| D13 | Land on main (owner rule, 22 Nov). | Finished work lands on main through a real PR meant to merge; no never-merge or CI-only drafts; every custody ref ends in a landing PR or a recorded disposition. Enforced by the merge job and by `health` checks that fail (see "Health"). |
| D14 | Merge job mode for the first project. | **Hosted** (removed: the factory ships no workflow; the checks machine lands) (a GitHub Actions workflow on the protected main, merge credential in an environment secret). A separate-user runner stays supported for teams that cannot use Actions. Technical call delegated by the owner (22 Nov). |
| D15 | Who approves specs. | **The reviewer account** (primary family under `cross-family`); a person approves only owner-class labels. Delegated call (22 Nov). |
| D16 | Branch protection on kit main. | **On now** with the required CI checks, no force-push, no deletion; required approvals are added once the bot accounts exist. The first project's main is protected when it adopts the kit. Delegated call (22 Nov). |
| D17 | REGISTER.md and the mistake tracker. | **Deleted in phase 5**; their history stays in git. Delegated call (22 Nov). |
| D18 | Postgres driver. | Removed with the Postgres backend; the core stays standard-library only. |
| D19 | Receipts for kit work. | **One batched receipt per phase**, not per PR. Delegated call (22 Nov). |

## Architecture

- **Coordination:** one transactional store, `.factory/factory.db` (SQLite, WAL, gitignored), or Postgres via
  `FACTORY_DATABASE_URL`. Tables: `meta`, `agents`, `announce`, `assign`, `tasks`, `notes`, `landed`, `runs`.
- **Authority:** protected main, the merge job and GitHub accounts. A task is landed only when a commit on main
  carries the trailer `Task: <id>`.
- **Task rules:** `docs/tasks/<id>/task.json` and `contract.md` on main, read by the merge job from main only.
- **Roles:** human owner; lead; captain (a builder with an area plan); builder; reviewer. Scripts: runner, merge
  job, mirror, reaper.
- **States:** open, claimed, review, landed, parked; dropped by a person only.
- **Enforcement:** branch protection, the merge job, a pre-tool hook.

### Roles and model families

| Role | Account | Family (`cross-family` profile) |
|---|---|---|
| Lead | builder account | primary |
| Captain, builder, spec writer | builder account | secondary |
| Reviewer (spec always; code by risk) | reviewer account(s) | primary |
| Owner | a person | — |

### From v0.3 stages to v0.4 states

| v0.3 stage | v0.4 |
|---|---|
| intake | root task, open, no manifest yet; `parked: needs-info` when Goal or Acceptance is missing |
| spec | the spec task `<id>.s` (open, claimed, review, landed); its PR lands manifest, contract and failing acceptance tests |
| build | claimed |
| gate | the merge job grading (not a state) |
| review | review, only when the risk table asks |
| human | `merge_mode: person`, or an owner-class approval |
| done | landed |

## The merge job

One PR at a time, oldest first:

1. **Identify:** targets main, not a draft, exactly one `Task: <id>` line in the body.
2. **Rules from main:** the task manifest on main. A spec task may change only `docs/tasks/<X>/**` and the
   acceptance roots; an interface task `<X>.0` also its parent's paths.
3. **Scope:** every changed file inside the allowed paths (full file list). Behaviour and fix PRs may not touch
   acceptance paths, `docs/tasks/**`, `.factory/**`, `.github/**` or the kit.
4. **Risk:** manifest risk, plus `risk_paths` matched on changed files, plus `spec` for spec and interface tasks.
   An unknown label counts as security. Labels only add risk; nothing removes it.
5. **Compose:** a clean worktree at main's tip with the PR head merged; a conflict refuses and says to merge main in (agents never force-push, so not a rebase).
6. **Grade** with commands from main: the project `test_cmd` (with acceptance test files removed: they run through
   each task's `accept`) and every landed task's `accept`; the task's own
   `accept` must pass; for spec and interface tasks, `contract-lint`, the manifest check, and each NEW acceptance
   test must FAIL. A timeout is a failure.
7. **Report:** commit status `factory/grader` on the head; on failure, the last 60 log lines as a comment.
8. **Approvals** from the risk table: the latest review per required account is an approval on the current head.
   Missing: `factory/review` pending, stop.
9. **Merge** (`merge_mode: job`): squash with a head-match guard, message ending `Task: <id>`. If main moved,
   repeat from step 5.
10. **Close the parent** when its last child lands and the parent's `accept` passes; otherwise open a fix task.

The merge job never reads rules from the PR, never accepts a result file, and never retries without a new head.
Deploy runs only for a commit on protected main; git notes are a log, never a permission.

### Risk table (defaults, `risk_policy` in `.factory/config.json` on main)

| Label | Approvals |
|---|---|
| none, docs, test | none |
| spec (every spec and interface task) | one reviewer |
| ui | one reviewer |
| security, access, database, tenant, ci | two reviewer accounts, or one reviewer and one owner |
| partner, spend, install, seats, credentials | one owner |
| unknown | as security |

`risk_paths` maps globs to labels (for example `migrations/**` to database, `**/auth/**` and installer, settings,
workflow and authority paths to security), so leaving a label off cannot avoid review.

### Where it runs

| Mode | How | Protection |
|---|---|---|
| hosted (removed) | grading in Actions on `pull_request` with no secrets; a separate job started from main held the merge credential. The factory no longer ships it: the owner refuses hosted runs and a public repository can add its own. | (was strongest) |
| separate user | another OS account holds the credential; graded commands run with a scrubbed environment | strong on one machine |
| solo | one user | convenient, not tamper-proof; the status page says so |

## Store and commands

Removed. The design above described a coordination store that agents
reached through a command layer: claim, lease and release commands, a board of notes, announcements and assignments,
a mirror of landed work, a reaper, and a Postgres backend for several machines. The agreed process does not use any of
it: work is a card, the runner and the checks machine move it, and every decision is read from GitHub and `main`. Those
commands, the store runner, the owner digest, the activity report and the Postgres backend were removed. What stays is the
kept commands (`init`, `setup`, `doctor`, `protect`, `run`, `status`, `health`, `page`, `machine`, `scan`, `scan-diff`).
No store file is left: nothing in the kit uses SQLite, and what the monitor and the runner write is the hash-chained
records of `records_dir` (`scripts/sfk/records.py`). The older checkouts' `.factory/factory.db*` is still ignored.

### Coordination tables: who reads and writes (removed with the store; kept as the record of the design)

The store was coordination only (principle 1). Agents reach it through `factory` commands, never by raw SQL, so the
command layer enforces this matrix; in Postgres the agent role has no DDL and no access to `runs`.
Every statement has a time limit and every write a size limit.

| Table | Holds | Lead writes | Builders write | Reviewers | Runner and scripts | Everyone reads |
|---|---|---|---|---|---|---|
| `announce` | orders to the whole team | yes | no | no | no | yes |
| `assign` | owner, captain, crew and deputies per area | yes | no | no | reaper clears expired | yes |
| `tasks` | the task tree: state, parent, depth, paths, lease, verdicts | add, priority, unpark | claim, split, park, verdict, submit | no | reaper, mirror | yes |
| `notes` | open board: plans, progress, questions and answers | yes | yes (own rows, capped size) | yes | no | yes |
| `landed` | finished work: commit on main, grade result | no | no | no | mirror from `Task:` trailers on main only | yes |
| `runs` | the runner's run log (the hash-chained tool-call, block, flag and transcript records live in `records_dir`) | no | no | no | runner only | owners and the offline monitor |
| `agents` | slot, runtime, heartbeat, isolation level | no | heartbeat only | heartbeat only | runner | yes |

## Identity and enforcement

- **Accounts:** builder account (push `task/*`, open PRs); one or two reviewer accounts; the merge credential (merge
  job only); owners. GitHub does not let an account approve its own PR, so a separate reviewer account is real
  separation.
- **Branch protection on main:** PRs only; `factory/grader` required; merging restricted to the merge credential
  (or people in `person` mode); no force pushes or deletion; CODEOWNERS gives `.github/`, `.factory/` and the kit to
  the owner. `factory protect` applies it; `doctor` reads it back; the runner refuses to start without it in
  separate-user mode. (The organization's plan supports protection on private repositories; today
  neither kit main nor the first project's main is protected.)
- **Pre-tool hook** (Claude Code; the Codex equivalent is recorded separately): blocks pushes to main, force
  pushes, merges and approvals, writes to `refs/notes/factory`, reading tokens or `.env`, and edits outside the
  agent's task paths, of acceptance paths in behaviour tasks, or under `.factory/`, `.github/` or the kit. Three
  blocks in a turn end it and park the task. The installer writes a narrow headless allowlist; the hook refuses.
  The guard answers before the tool's own limit for a hook does, because a hook that passes that limit is not taken as
  a refusal: a command, path or pattern over the limits in `scripts/freshstart/timing.py` is refused before any
  parsing, a timer started at the guard's entry refuses the call by itself when the judging runs past the guard's
  deadline (an alarm signal in the main thread, a watchdog thread where there is none: both are in Python 3.9.6, on
  Linux and on a Mac), and the settings written for each tool give the hook a limit of its own, longer than that
  deadline.
  An agent's review counts for landing only once the runner has said the run that made it ended guarded: after each
  reviewing run the runner writes one line on the pull request under its own account ("Factory: guarded review <id> by
  <account> on <head>", with " family=<family>" after the head when the relay made the review: the family is what the relay
  stamped on the run, read from the runner's own record of it, never from the review's text or the agent), and the merge job counts an agent account's review only when such a line, written by the
  account the settings name as the runner's (`accounts.runner`) or by the merge job's own account, and by no other (an
  owner's comment is not believed: in a pool of two the owner's login is also the reviewing agent's), names that
  review's id, account and head. The family a rule that needs a second model family counts is the line's, not the one the review's first line claims: a line with no family (a review that did not come through the relay) counts for a rule that allows one family, and for none that needs two. No line (the minutes between the review and
  the runner's judgment, a runner that stopped, a run that left no record of the guard's decisions, a tool whose
  run the guard is not seen to have judged outside a container) means the review does not count. A run that is
  not judged guarded has its account's reviews dismissed on GitHub (the runner's own call) and its card parks with one
  choice, run the review again. Where the owner's typed answer (nothing here reaches a cloud or a server) stands for the
  files as they are, a run whose hook was not seen is no new reach: its line ends with "by the owner's record", and the
  merge job counts such a line only while the same record stands and the pull request is covered (no changed file named
  like a deploy file, a workflow or a caller of scripts, no new sign of a deploy in what it changes, every changed file
  listed and read); the line is written only where the tool has no wired hook and no container, never for a run the
  canary parked (a script that starts to deploy within the same pull request is caught only after it lands). A review by an account that is no agent's (an owner's own, as a record or on its own login) is not touched. A limit: in practice mode the agents act
  under the same GitHub account as the runner, so an agent that set out to could write that line itself; practice mode
  is a net for mistakes, and in real mode, with the relay, agents hold no token.
  A package script is run by name (`npm run X`, `yarn X`, `pnpm X`, `bun run X`, `npm test`) only when the project's
  checks call it (`test_cmd`, `fast_check_cmd`, `format_cmd`, each gate's `cmd` and `setup_cmd`, `grade_setup_cmd`, and
  what those scripts call), a workflow that runs on pull requests runs it, it is a plain `lint`, `typecheck`,
  `format:check`, `test*` or `build` script whose text and calls hold no release word (and the owner has not struck it in
  `agent_scripts_no`), the task's plan names it (`scripts` in `task.json`) or the owner listed it in
  `agent_scripts_ok`: what any other script does to a database or a server is not read from the project's code. Nothing under the
  project's own `.factory/` folder and no script of the checkout above the work area is run, and a runner that
  discovers files (`unittest discover`, `pytest`, a shell pattern) is judged by every file it takes in.
  What an agent may read: its work area, its run folder, the system folders and all of the temp folders (another
  project's scratch kept there is open to it). The project's own checkout above the work area (the folder `FACTORY_ROOT`
  names), the other work areas under `.factory/work/` and the whole records folder beside the project
  (`.factory-records`) are closed to its reads, by any path, a link included; the allowance for temp folders does not
  reach them, so a project kept under a temp folder is judged the same. A path that resolves to a hidden file of the
  project (from the checkout, another work area or a link) is refused as hidden. The run's own folders, its home and
  its temp folder are read, and git reads its own folder, which is git's work and not the agent's command. The whole
  records folder is closed to writes too. Any command is judged by its path words (the word, what follows `=`, `@`,
  `file://`), whether the guard knows it as a reader or not; a refused read above the work area stops that one call and
  does not halt the team (what still halts it is a security block: the owner's approvals and records, a sign-in, a push
  to main, a change to the owner's branches, remotes, tags and settings). A listing after a `cd` upward with no name is
  not judged (it shows names only) while `ls ../../..` is refused; `git worktree list` and `git ls-tree -r main` print
  the names of hidden files: names are not hidden, contents are. A pattern or brace list
  inside the work area (or a temp folder) is judged by the files it matches at the time: braces are spelled out and
  the pattern is expanded as the shell would, and it is refused, naming the file, when one of them is a credential
  (`cat [k].pem` with `k.pem` there); with none such it runs (`ls build*`, `rm -rf build*`). A link that leaves the work
  area is not followed and is refused. A pattern over 10,000 files, or one that takes more than two seconds, is judged
  by what it could name instead. A file created later in the same command is the stated limit. A pattern that leaves
  the work area is judged by the outside-the-work-area rule and by what it could name. A `cd` or `pushd` to a folder the shell picks when the command runs (`$(...)`, a backtick, a variable other than `$PWD` and
  `$HOME`, a glob) is refused, as is a path of that kind given to a command that copies; `env -u HOME` is refused as
  `unset HOME` is, and so are `export -n HOME`, `declare +x HOME`, `read HOME`, a `HOME` or an `env -u` name built when the
  command runs, and a `CDPATH`. `env -C`, `make -C`, `git -C` and `tar -C` are judged as a read of the folder they move
  to, and `ln -s` as a read of its target. In practice mode the guard is a net for honest mistakes and for an agent that
  works with it; a program that runs code (a one-line script in any language, `sudo -H`, `su`) can still go where a text
  rule does not follow, and only real mode's container holds one that is set on it. For a search of the tree, a diff or a pattern a file is a credential file by what it holds as well as by its name: a
  tracked file of plain settings (an `.npmrc` with `save-exact=true`) and a public certificate are not, a tracked file
  with a secret in it is, and an untracked or ignored one with such a name is whatever it holds; the guard reads a
  tracked one itself to judge, and never for the agent's command. A refused search names every such file in one sentence and gives one command that leaves them all out
  (for git the form that matches at any depth, `':(exclude,glob)**/.npmrc'`; past ten files the refusal says to name the folders to search);
  the exclusion is never itself read as a reading of the file. It does not halt the team; a named read of the file
  still does, and a named read of a public certificate too: the guard judges a name by its name. A copy, a clone or an
  `xargs cat` of the tree is judged as a broad read; `git log -p` over an older commit is judged by the tip, so a
  token that only an older commit holds is a stated limit: the guard judges the tip's copy of a credential-named file as well as
  the disk's, and history older than the tip is not read. A `git archive` is judged like a copy, `diff -r` of two folders is a broad read, and a
  recursive read of a folder outside the git tree is judged by the credential-named files it holds, looked at up to a fixed count and time; past
  that the refusal says so. The one command a refusal prints leaves out every file of those names (plain files of the same name too), is never
  printed for a pipeline or for a name with a quote, space-like or glob character in it (the refusal then says to name the folders to search),
  and `GIT_LITERAL_PATHSPECS` or `RIPGREP_CONFIG_PATH` on the command make an exclusion untrusted. The content test applies only to files
  with a credential NAME: a key pasted into `deploy.sh` is for the secrets look and the publishing scan, not this guard.
  A pathspec's magic (`':(icase)*RC'`) is taken off before the word is judged, with the case folded for `icase`. A broad read is judged in the
  folder the line runs it in, after its own `cd`, `pushd`, subshell or `git -C` (a path built when the command runs is the one-call refusal), so
  a copy of the tree elsewhere is read as the tree is; `env -C` and `env --chdir` are the same, and `~+` and `~-` are refused as a folder to move to. A file named `secrets.*` or `credentials.*` is judged by what it holds, and there a list or
  an array of strings counts whatever its key. The tip's copies of the credential-named files are read in one call. No command is printed for a
  `git clone`, a variable, a folder outside the tree, a line of more than one command or a group, or a form whose exclusion is not trusted; for a line of one command the
  exclusion goes after its own words. The guard reads no tool's option grammar for an exclusion: a file is left out only when the reading
  command ends with the exclusion the kit prints, one for every file it would read (`-- . ':(exclude,glob)**/NAME'` for git, `--exclude=NAME` for grep, `-g '!NAME'` for rg), with no bare `--`
  and no option waiting for a value before it for grep and rg, and nothing of the line's other commands, comments or quoted program text counts. A grep is read as GNU getopt reads it: a long option is any unique start of it (`--rec`, `--dir=rec`, `--dereference-rec`), `-d recurse` stands anywhere among the options, an option that takes a value takes the next word (so `-m 1`, `-A 3` and `--include x` are no paths), and a word built when the command runs among its words is read as a tree search over the paths it names, a bare substitution among them being refused. A recursive search is `-r`, `-R`, `--recursive`, `--dereference-recursive` or `-d recurse` of `grep`, `egrep`, `fgrep`, `zgrep`, `ugrep` and `ug`, and `rgrep`. A glob or a brace list in a path is expanded as the shell does (past two thousand paths, or with `~-`, the call is refused) and every result is judged as typed; `~+` is the folder the shell is in. A recursive reader given its paths by `xargs` or `find -exec`, or one that follows the links it finds (`grep -R`, `rg -L`, `tar -h` (also bundled as `tar chf`), `zip` without `-y`, `cp -L`, `rsync -L`, `find -L`), is judged over every link under the folders it could be given that leads to a folder or a credential file, and a line that makes a link (`ln -s`) and follows links in the same line is refused. A path given to a broad read is judged as the folder it really leads to, so a link inside the project to a folder (in the tree or outside it) is read as that folder is. A redirection that ends the command (`2>&1`, `> out`) is no part of the end, and the printed exclusion goes before it. The name after grep's `--exclude` or `--exclude-dir` in the space form is a name to leave out, not a read of it. Any other form is refused with the
  command that does it, or with none where none can stand (a `--` before the end). One plain change of folder is followed (`cd DIR && …`, `pushd DIR; …`, `env -C DIR …`, `git -C DIR …`, a subshell inside its brackets); a
  line with a second `cd` or `pushd`, a `popd`, a `cd -`, an `OLDPWD=`, or a change made inside brackets the read is not in, is refused for a broad read: change folder once, plainly, in the same command as the read. A file that cannot be read as text (a binary key store) is a
  credential file for a broad read. `.dockercfg` and `.htpasswd` are named; a `.tfvars` file counts when it holds a
  secret. A recursive search of the work area (`grep -r x .`) reads what is in it: the guard's refusals for a
  secret-named file apply to named reads, to patterns by what they match, and to a search over a git tree that holds
  one (`check_routes`). A listing after `cd /` or `cd ~` with no argument is not judged against the new folder
  (`ls ..` and `cd /; cat *` are).
  A folder of the project's own named like a sign-in tool's (`.aws`, `.kube`, `.azure`, `.fly`, `.bluemix`, also
  `deploy/.kube`) is closed to an agent for reading, editing, listing and `git add`, because the guard goes by the
  name: rename the project's folder (for example `deploy/kube`), or let a person change those files. In an agent's run
  `~` is the run's own home (the launch sets it, and a command that sets `HOME` to a built or outside value, in the spellings the guard knows, is refused); where `HOME` is
  the owner's real home, `ls ~`, `grep -r x ~` and `find ~` are outside the work area, as `~user` always is.
- **The git folder an agent shares with the owner:** an agent works in a git work tree of the owner's own repository, which
  shares with the owner's checkout every branch, tag, remote-tracking ref, replace ref and note, the stash, the object store,
  the hooks and the repository's settings file, so a git command in the work area can change what the owner sees and what
  the owner's own git commands run. One principle decides every such command: an agent's git commands read anything that is
  not hidden, and write only its work area's files and index, commits on its task branch and its task branch on the remote;
  every other write into the shared git folder is refused, with a sentence that names the rule and, where there is one, the
  honest way (to set work aside, commit it on the task branch; to look at another branch, `git switch --detach origin/NAME`).
  So an agent creates, moves or deletes no ref but its own branch (no `switch -c`, `checkout -b`, `branch NAME`, `tag NAME`,
  `update-ref` of another ref, fetch or push refspec with a local destination, `fetch --prune`, `remote prune`); puts its work
  area on no other local branch (its next commit would move it); uses no stash; writes no git setting in any form (the kit
  sets the identity of its commits through the environment) and passes with `-c` only a short list of display and merge
  settings (`color.*`, `core.quotepath`, `core.abbrev`, `diff.context`, `log.date`, `advice.*`, `merge.conflictstyle`,
  `pull.rebase` and a few more: nothing that names a program or a path, and `core.pager` is not on it, since `--no-pager`
  does the same); and runs no `replace`, `notes` write, `submodule` write, `gc`, `repack`, `pack-refs`, `maintenance`,
  `lfs install`, `filter-branch`, `filter-repo`, `fast-import`, `rerere`, `bundle` that makes or opens one, `rebase` of
  another branch or with `--exec` or `--update-refs`, or `bisect run`. Reads and the ordinary work on its own branch stay: the
  forty commands the tests name (`status`, `add`, `commit`, `reset`, `rebase origin/main`, `merge origin/main`,
  `cherry-pick`, `revert`, `fetch origin`, `pull`, `push -u origin HEAD:task/N`, `branch --list`, `config --get ...`, `bisect`
  and the rest). Which refusals halt the team (the owner's decision of 29 November 2026): a read of a git setting (`config --get`, `--get-all`,
  `--get-regexp`, `--list`), even of `core.hooksPath`, runs and halts nothing, and a harmless habit command refuses that one
  call with the way out and halts nothing (`git stash` in any form, creating a branch or a tag, `git gc` without `--prune`,
  `fetch --prune`, `config user.name` and `user.email`, a git command the guard does not know). What cannot be an honest slip
  halts the team: moving or deleting a branch that is not the task's own (`-C`, `-B`, `-D`, `-M`, `update-ref`, a refspec onto
  another branch), deleting a tag, a write of a setting that names a program, a path or a remote (`include.path`,
  `core.hooksPath`, `pager.*`, `gpg.program`, `url.*`, `credential.*`, `remote.*`), `remote add` and `set-url`, `replace`,
  `reflog expire`, `gc --prune`, `worktree remove` and a push to a remote that is not origin. The package only reads: it returns facts about what a command would write (a ref, a setting,
  the stash, a push, a prune) and the core holds the one rule that refuses every fact that is not the task's own branch
  or a push to origin; a git command it cannot read, or does not know, is refused and never passed for being unknown.
  It pushes to `origin` only, and `bisect` is read for git 2.43 and later (older git is refused).
  The work area's own link to the repository is held too: the launch keeps the text of its `.git` file and of the two files
  in its folder of the shared git folder (`commondir`, `gitdir`) in the guard's environment, where an agent cannot write, and
  before any git command of an agent is allowed the guard compares them; a difference, a missing file, a folder or a link in
  its place is refused and halts the team, whoever the writer (an agent's own program can write these files, as it can write
  anything its account may; a program that rewrites the link and runs git in a child still reaches only its own work area, because the launch sets `GIT_DIR`, `GIT_COMMON_DIR` and `GIT_WORK_TREE` to the work area's own folder in the shared git folder, the shared folder and the work tree, and git takes them before it reads the `.git` file; an agent's own words that set, unset or clear them are refused; the stated limit is a program that clears them for its child. Under them `git clone` in the work area fails, and a git inside a nested repository reads the work area's instead). A `-c` key that
  names no program, no path and no remote (`user.name`, `gc.auto`) refuses the one call; a key that may halts, and
  `core.pager` passes only as `cat` or empty. `git update-ref --stdin` is refused for the one call, because its input is not
  read: name the ref on the command line.
  The same rule refuses what runs a program or moves the work somewhere else: an option that names a program in any git
  command (`--upload-pack`, `--receive-pack`, `--exec`, `grep -O`, `--open-files-in-pager`, `--ext-diff`, `--extcmd`, also by
  its unique prefix), `difftool`, `mergetool`, `help -w`, `bisect run` and `visualize`; `git init` (a work area is a
  repository already) and `git clone` unless into the work area and with no template, program or separate git folder;
  a file git is told to write outside the work area and the run's temp folder (`--output`, `-o` of `format-patch` and
  `archive`, `--prefix` of `checkout-index`, `-O<orderfile>`); and any variable or top-level option that points git
  somewhere else or names a program (`GIT_DIR`, `GIT_COMMON_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE`,
  `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_NAMESPACE`, every `GIT_CONFIG*`, `GIT_PAGER`,
  `GIT_EDITOR`, `GIT_SEQUENCE_EDITOR`, `GIT_EXTERNAL_DIFF`, `GIT_SSH`, `GIT_SSH_COMMAND`, `GIT_ASKPASS`,
  `GIT_PROXY_COMMAND`, `PAGER`, `EDITOR`, `VISUAL`, `--git-dir`, `--work-tree`, `--namespace`), plain, through `env` or
  exported earlier. The runner starts every agent with none of them (`agents.role_env` builds its environment from the
  short allowlist of `common.clean_env`, which holds none of these names). A push of the task's own branch to `origin`
  may be forced (`--force-with-lease`, `-f`, a `+` refspec), because a rebase needs it; any other force is refused. A
  write of a setting whose value is no program, no path and no remote (`core.autocrlf`, `pull.rebase`, `push.default`,
  `safe.directory`, `core.filemode`, `user.*`) is a habit form and refuses the one call. One write the rule lets through
  is what git does by itself inside the shared folder for an allowed command: the objects of a commit, and `packed-refs`
  when `bisect start` runs. The editor and the pager are the machine's own and are set by no agent, so `commit -e` and
  `rebase -i` stay. A `diff.external` or a text-conversion driver the owner configured runs on a plain `git diff`, as the
  owner meant it to: the owner's settings are a stated limit. `bisect` writes only the work area's own folder, since git
  keeps the bisect refs per work tree. What this does not reach: a program the agent writes that runs git itself, and a git
  alias, hook or setting the owner made.
- **Secrets:** `land` and the grader call gitleaks when installed; push protection on; built-in patterns are the
  fallback and must catch Anthropic, fine-grained GitHub, Stripe, AWS secret and SSH private keys.

## Safety model: three layers

A team of agents is safe to scale only when containment keeps pace with what the agents can do. The kit follows
the layered model of the public 1,000-agent run (sandboxing, real-time monitoring, offline monitoring) and
adapts it to a kit that runs on the user's machine or a hosted runner. "Built" means in the kit today; everything
else names its task.

**Threat model** (`THREAT_MODEL.md`): a builder or reviewer agent that is misaligned or has been steered;
an outsider who writes an issue, PR body or document that tries to instruct an agent; a task split into harmless-
looking halves (decomposition); an agent that probes or tampers with its monitors; leaked credentials. Out of
scope: a compromised owner account or GitHub itself.

### Layer 1: containment (an agent cannot reach what it must not touch)

| Control | State | Task |
|---|---|---|
| Agent pushes only `task/<id>`; never main | built (pre-push hook) | agent pushes refuse the deploy branch |
| Branch protection: PRs only, checks and an approval of the last push; CODEOWNERS for `.github/`, `.factory/` and the kit | built (`protect`, `doctor` reads it back) | `protect`: protection and CODEOWNERS |
| A branch is bound to its task (`Task:` trailer must match the branch) | built (merge job refuses `task/B` carrying `Task: A`) | branch bound to task |
| The merge job refuses conflicts and unrelated or non-ancestor history | built | merge job refuses unrelated or non-ancestor history |
| Each agent's environment comes from an allowlist; it never holds another role's token | built (with `relay: true` it holds no token or model key at all) | agent environment from an allowlist; never another role's token |
| Project tests run on PR code with a scrubbed environment | built | grading runs PR code with a scrubbed environment |
| Untrusted issue text (written or edited by an account without write access) sends the card to a person | built | untrusted issue input |
| Sandbox per agent: no network except a relay, no sibling worktrees, store or kit, unprivileged user, CPU, memory and disk limits; `doctor` reports the isolation level | built (`sandbox.runtime: docker` or `podman`; default `none`) | sandbox adapter and reference container runner; per-agent resource budget and start limit |
| Credential relay: tokens stay with the runner; push, PR and store calls go through a socket that stamps the agent's identity from outside | built (`relay: true`; a boundary only inside the sandbox) | credential relay with identity stamped outside the agent |
| Kernel hardening (no modules, lockdown) | delegated to the sandbox runtime; the reference runner drops every capability, sets no-new-privileges and keeps the runtime's seccomp profile (`sfk/sandbox.py`) | container sandbox |
| Store role without DDL; statement time and write size limits | built for SQLite; the Postgres backend was removed | store limits: statement time, write size, store size; agent store role without DDL |

### Layer 2: real time (every action is checked before it runs, and a failed check blocks)

| Control | State | Task |
|---|---|---|
| Deterministic pre-tool hook (pushes, merges, approvals, tokens, paths) | built (Claude Code; shell writes parsed best effort) | pre-tool hook and allowlist |
| Action classifier on every tool call for every runtime; sees actions only, so reasoning cannot persuade it; an error or timeout blocks | built for Claude Code (rules or `classifier_cmd`); other runtimes open | real-time action classifier, every runtime, fail closed |
| Block scope: a security-class block halts every agent until an owner runs `factory resume`; a scope-class block parks the task | built (Claude Code agents stop at their next call; the runner starts none; `claim` refuses) | block scope rule and team halt |
| Reviewer sees evidence (diff, spec, tests, checks), never the builder's narrative | built (prompt from `sfk/evidence.py`; the hook refuses PR-text reads for Claude Code reviewers; `git log` messages are readable) | reviewer judges evidence, not narrative |
| Secret scan of every change (gitleaks, built-in fallback) | built | secret scan: built-in patterns and gitleaks |

### Layer 3: offline (the whole run is reviewed afterwards, across agents)

| Control | State | Task |
|---|---|---|
| Append-only run records outside the agents' reach | built (hash-chained file in `records_dir`, optional HMAC key; agent isolation from it needs the sandbox) | append-only run records outside agent reach |
| Transcript and communication monitor (notes, announce, PR text) | built (transcripts, notes, PR bodies; rules plus `monitor_cmd`; `announce` not yet scanned) | transcript and communication monitor |
| Cross-agent replay of a run through the current monitors; findings filed for owners | built (`review-run`; findings printed, not filed) | offline cross-agent review and replay |
| Red-team suite (sabotage, decomposition, monitor tampering, credential probe) in CI; rerun on every monitor change | built (`THREAT_MODEL.md`: 11 threats, 39 attack and 7 benign scenarios in `tests/redteam/`, a CI step of its own on every push) | threat model and red-team suite in CI |
| Activity counters and report: per-table reads and writes, tool calls, blocks, flags | partial: `stats --html` report built (per-table counts, task tree over time, agent positions, open PRs); tool calls and flags arrive with the hook | activity counters; activity report |

With `sandbox.runtime: none` (the default) the kit is **not an isolation boundary**: agents run as the invoking
user with network access, and `doctor` says the agents run as you. With `docker` or `podman` each agent runs in the
reference container behind the credential relay, and `doctor` reports `isolation: container`.

## Health (owner rule D13 as checks)

`factory health` exits non-zero, and fails the status check, when any of these is outside its limit:

| Reading | Limit |
|---|---|
| Days since the last merge to main | under 2 |
| Open PRs marked never-merge, CI-only, or draft with no activity for 48 h | 0 (a stale draft closes with a link) |
| PRs whose base is not main and that state no path to main | 0 |
| Custody refs (`wip/*`, `review/*`, `task/*`) with no PR and no recorded disposition | 0 after 24 h |
| Finished work unpushed | 0 after 2 h |
| Open PRs older than 2 days | 0 |
| Open PRs over 400 changed lines, additions plus deletions | 0 (large work lands as switched-off slices) |
| Open `decision` issues older than 24 h | 0 |
| Open `decision` issues with no `Default:` line, the choice that applies if no ruling comes | 0 |
| Branches already merged into main and left for over 7 days | 0, unless recorded in dispositions |

The limits above come from the lessons the first project taught, in [LEARNINGS.md](LEARNINGS.md).

A custody ref that will never need a PR is recorded on main in `.factory/dispositions.json`
(`{"refs": {"<branch>": "<why>"}}`), so the disposition is itself reviewed. A PR based on another branch passes when
its body says how it reaches main ("path to main: ...", or "lands via #N"). Without GitHub access the PR readings
cannot be taken and `health` fails. A PR or decision with no readable creation time, or a PR with no readable
size, counts as over its limit. The merged-branch reading takes GitHub's merge time of each merged PR whose branch
is still on the remote, read with `git ls-remote` so a single-branch clone is covered (squash, rebase or merge alike), unless an open PR uses that branch again. A branch name merged more than once is aged from its latest merge into
main; a merge time that cannot be read (empty or malformed) counts as overdue. Every closed-PR row must carry a number, head and base branch
names, the base repository, the head repository (null only for a deleted fork) and a `merged_at` key (null: closed
without a merge); a row missing any of these makes the reading an error, never a dropped row.

## Runner

Every `poll_seconds` (30): mirror sync; reap expired leases; one merge-job pass (solo and separate-user modes);
start any missing agent headless in its own worktree with `FACTORY_AGENT` set; heartbeats; a reminder to the lead
every `reminder_minutes` (90) with time and budget used and left, tasks by state and every parked task; stop
offering work under a root over budget. Two change requests on one PR park the task (`review-rounds`), keeping the
two-round limit. Infeasible parks, never drops.

### Lessons from the 1,000-agent run applied to the runner

- **Agents misjudge difficulty and stop early.** Helpers there judged 47 of 60 statements infeasible; most were
  then proved. So an `infeasible` verdict parks a task only with a second agent's or the lead's agreement, parked
  tasks are re-offered to idle agents, and the owner digest lists every disagreement.
- **Keep going.** Every running agent (not only the lead) is told its time and budget left; an agent that exits
  with budget left and nothing submitted is counted as an early stop and its task re-offered.
- **Swarm the hard part.** The lead can let N agents split one task; crews have a captain who posts the plan, and
  `next` prefers the crew's tasks. A parent proceeds assuming its children's contracts, so the
  tree works in parallel.
- **Questions go to the lead,** not the owner: `note --ask` opens a question the next lead reminder lists.
- **Restart from a save** with an extended budget, without double claims.

## Scale

The design must hold from one laptop to many machines and thousands of tasks without changing what counts as done.

| Pressure | Limit it hits | Design answer |
|---|---|---|
| Many agents on one machine | memory, disk, CPU near 100 agents (from the Anthropic run) | runners on several machines share Postgres; each holds its own agent slots; per-agent resource budgets cap how many start |
| Concurrent claims | lost updates | one transaction per claim; Postgres advisory locks; 5 s statement limit |
| GitHub API rate limits | about 5,000 requests per hour per account | mirror uses conditional requests (ETags) and webhooks when available; polling is the fallback |
| One PR merged at a time | merge throughput | the merge job batches independent PRs (disjoint paths) through GitHub's merge queue when enabled, else in order |
| Regression grading grows with landed tasks | grading time | run every `accept` whose paths the PR's changes reach, plus a full run on a schedule; a full run before any deploy |
| Deep task trees | cost and scope creep | caps per root (defaults depth 4, 12 children, 200 open tasks), all config values; the 1,000-agent run needed depth 10 and 2,418 tasks, so parent assumes children; caps at large scale tests that scale |
| Large repositories | worktree and checkout cost | sparse worktrees limited to the task's paths plus the acceptance roots |
| Lost store | coordination state | `db rebuild` from main and GitHub; notes are lost by design |

## What makes it different

These are the properties to build and to state publicly. Each is to be checked against existing tools before it is
claimed as unique.

1. **The agent cannot mark its own work done.** Done is a trailer on protected main written only by the merge job,
   after tests read from main pass. No typed evidence anywhere.
2. **Tests before code, proven to fail first.** A spec task lands acceptance tests that must fail; the builder
   cannot edit them.
3. **Cross-family review as an option no other harness enforces by account:** one model family builds, another
   approves, and GitHub accounts make it real.
4. **Any agent runtime.** Claude Code, Codex and other CLIs plug in through one adapter (start, stop, heartbeat);
   the kit does not depend on a vendor.
5. **Zero-server start, cluster-scale later.** One SQLite file on a laptop; Postgres and several runners for a
   fleet; the same commands.
6. **A public scorecard per project:** hours from issue to landed, agent minutes, cost, human touches, failed
   grades and review rounds, generated from GitHub and the store, never from agent reports (and a badge).
7. **Safe by default for open source:** no `pull_request_target`, no secrets in grading, the merge credential
   never runs PR code.

## Open-source readiness

- Package: `pipx install kilburn` (standard library only); stable CLI and exit codes under semver;
  a published JSON schema for `task.json` and `.factory/config.json`.
- Adapters: a documented runtime adapter interface and a storage interface, each with a
  conformance test suite outside contributors can run.
- Docs for outsiders, an example project that goes from issue to landed in solo mode in under ten minutes,
  a security policy, a contribution guide, and no internal ids.
- No telemetry. Nothing leaves the machine except calls to GitHub and the chosen model runtimes.

## Build plan

"v0.3" says what the v0.3 core already does. Every task lands as a reviewed PR on main.

**Where it stands (external review, 22 Nov).** Until 22 Nov the phase 2 rows were done only in isolation: the runner
pushed `factory/<n>` with `Closes #n`, which the merge job refuses. The runner now uses the merge job's scheme (card
#n is task `n`; the spec stage lands `docs/tasks/<n>/` and failing acceptance tests through a `task/<n>.s` PR; the
builder's PR is `task/<n>` with `Task: <n>`; both sides compute the needed reviews the same way and reviews are bound
to the head read), and `tests/test_e2e.py` runs one card from issue to two merge-job
landings with no network. That is a test, not a real run: phase 6 is still 0/4. The coordination store (phases 1
and 3) is not on that path: the runner does not use it, and no store, Postgres or scale work comes before five real
issues land. Every approval is a GitHub review on the exact head; by default a plain code change (risk
`none`) needs one.

The v0.3 task table was kept one row per file, so PRs that move different tasks never conflict; it is now a record in
[`docs/history/plan-v0.3/`](history/plan-v0.3/README.md). Print it with
`python3 scripts/factory.py fragments table docs/history/plan-v0.3`.

Order (revised 22 Nov): the joined path above, then phase 6 on five real issues, before any more store, scale or
safety work; a task is added only when a real run shows the failure. The repository goes
public only after phase 6 and the owner's yes.

## Risks and limits

- **Tests can be gamed.** Mitigations: every spec reviewed; new tests must fail first; builders cannot touch
  acceptance paths; the spec author cannot build the task.
- **Identity on one machine is soft.** Nothing important depends on agent identity; the checks machine holds the
  merge credential, not the agents.
- **One lead** is a single point of failure; it keeps no private state, so the runner restarts it.
- **SQLite ties coordination to one machine;** several machines need Postgres.
- **Regression cost grows** as every landed `accept` reruns on each merge; batching may be needed later.
- **Web-only seats** cannot run the CLI; they can review through their GitHub account.
- **The comparison has limits:** the Anthropic run had a perfect grader (a proof checker) and called itself a toy
  experiment. Software tests are a weaker judge, so the design rests on spec review and pinned acceptance tests.

## Open decisions for the owner

Technical calls are delegated (D14..D19). What only the owner can give:

- The bot accounts and tokens (builder, reviewer, merge job) when phase 6 needs them.
- The yes to make the kit repository public.
