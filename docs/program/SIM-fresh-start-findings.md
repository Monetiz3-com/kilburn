# What a simulation of adopting an existing project found

This is a record of 28 November 2026: three simulations run for the fifth landing, in which fresh agents played an
owner who adopts the kit on a project, and on a computer, that already have their own way of working with coding
agents. It is kept by the coordinator; the tasks made from it are in [wave 22](BUILD-W22.md), and what is true now
is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

## How it was run

Three agents each followed the kit's own guides literally, on scratch copies, in a sealed sandbox: the model tools
and `gh` were stand-ins that only recorded what they were asked, no token was present and the network was cut, so
nothing reached a real repository or a real model. One adopted a project that already carried an older install of a
tool of this kind and its own agent instructions (A). One adopted a very large project with long mandatory agent
rules, its own hooks, and deploys started by merges (B). One looked at the owner's computer: old chat sessions in
both model tools, two sign-ins, user-level settings, and two projects on one machine (C). Every finding is said here
in general terms; no project is named. What only a real model tool can show is marked in the tasks as something for
the real run.

The simulations reported 83 findings: 17 serious, 49 medium and 17 small. This was a simulation the owner asked for,
not a go-ahead round: it is not counted towards the two clean rounds, and its findings were not put to a second,
independent verifier; each task's reviewer judges its finding with its fix.

## An older install and the project's own instructions

- **A-01, serious.** Set-up trusts the repository name written in a settings file that came with a copied project
  over the copy's own git address, and does not ask or say. Proposed: if a settings file already names a repository
  that differs from `origin`, stop and ask in words ("These settings name X; this folder's address is Y. Which?");
  always print the repository set-up will act on, in the summary.
- **A-02, serious.** Set-up writes its own meaning into settings keys that an older install's scripts and tests also
  read, without detecting or saying so. Proposed: when a settings file has keys the kit did not write (or a block an
  older install wrote), say in plain words which of the owner's existing scripts read it and ask before changing any
  value they read; or keep the kit's accounts under a separate name.
- **A-03, serious.** The page tells an owner to rename a document that other files and checks depend on, and set-up
  then writes its own document at the old name without checking what reads it. Proposed: delete the "move it" advice
  (use the marker route, A-07); before writing a file at a path that existed on main in the last commit, refuse and
  name the checks and files that mention it.
- **A-04, serious.** The questions that decide whether the owner's own checks keep guarding the main branch are not
  asked at the keyboard, are defaulted to empty, and the hand-over then removes the old checks from protection.
  Proposed: ask them at the keyboard when the project has CI (list the workflow names found, ask "must these stay
  green? y/n"); refuse the cut-over's step 6 and `protect --apply` while `project_checks` and `required_checks` are
  empty on an adopted project.
- **A-05, medium.** Set-up reads settings left by an earlier form of the same tool as its own earlier answers or as
  the project's own, and never says it found an earlier install. Proposed: detect (settings keys unknown to the kit
  plus a script/workflow that names `.factory/config.json`), print one plain paragraph naming what was found and
  what the kit will and will not touch, and ask "keep the old process running beside the kit, or retire it first?".
- **A-06, medium.** A settings key the kit does not know makes install and the code map refuse until set-up has run,
  although the pages say both work without it. Proposed: let `map` and `install --before-set-up` ignore unknown
  keys; say "run set-up (it will keep this key)" instead of "correct that answer".
- **A-07, medium.** Two places in the kit tell the owner different things to do with a document the kit wants to
  own, and the check runs only after the questions. Proposed: one wording in both places; run the check first,
  before any question; offer to put the kit's requirement lines in a separate file when the project already has its
  own master document.
- **A-08, medium.** When a project has its own agent instructions, the kit starts its agents with those instructions
  and its own skills both in force, and says nothing about the conflict or what to do. Proposed: at set-up, print
  one plain paragraph ("this project's own instructions CLAUDE.md/AGENTS.md will also be read by every agent; they
  say X; choose: keep both / tell the agents the kit's flow wins (writes a decision file) / stop"), and document
  `rules_decision`'s file.
- **A-09, medium.** The kit never compares the project's own agent instructions with the flow it installs, so
  contradictions between the two sets surface only when an agent is confused by them. Proposed: at set-up, list the
  instruction files found and the commands they name that the kit lacks (doctor already finds one); ask which
  workflow is in charge; tell the owner that the project's own checks may pin those files (a check that fails when
  an instruction file changes).
- **A-10, medium.** The kit writes into a folder shared by all projects and all earlier chat sessions and gives no
  guidance on what to do with the chats that existed before. Proposed: a short page section "Before you start: old
  chats" (finish or close them; the kit never reads them; they will see the new skills) and print it from `install`;
  fix the count.
- **A-11, medium.** On an adopted project the hand-over describes only what the kit itself has done, and says
  nothing about the project's earlier state or that it cannot. Proposed: say so in the file and in the command's
  output ("this hand-over knows nothing of work before the kit; read X, Y"), and point at the project's own status
  documents.
- **A-12, small.** The name the command prints is not the name the next command accepts, and the output says a pull
  request is made when it is not. Proposed: accept the short name, or print the exact `handover start` line; reword
  to "write it, then open a plan pull request".
- **A-13, medium.** The same command gives opposite advice about a timed merge workflow depending on whether set-up
  has run. Proposed: one wording: "leave it running until the cut-over; the cut-over will ask you to remove it".
- **A-14, medium.** Set-up tells the owner approvals are buttons, which they are only with the optional cloud
  machine. Proposed: say "a button on the page, or a command you copy, depending on where checks run".
- **A-15, medium.** Set-up uses account names from an old settings file as defaults and, when two roles clash, names
  the wrong one. Proposed: say where each default came from and name both roles in the refusal.
- **A-16, medium.** Set-up summarises changes to an existing settings file as a count of lines and calls the files
  it writes "all new". Proposed: print the changed values (old -> new) for keys that already had a value; list every
  existing file it replaces.
- **A-17, medium.** Set-up picks a test script by name and states it as "your tests" without saying how much of the
  project it runs. Proposed: also list the other test or check scripts found ("I also found: ... these are not part
  of the check") and ask.
- **A-18, medium.** When a compose file is present set-up starts it around the tests without checking that the
  chosen test command uses it. Proposed: ask "Do your tests use the services in compose.yaml?" and say the ports it
  will bind.
- **A-19, medium.** The steps for a new project tell an owner with an existing project to do something the program
  refuses, and the refusal's wording contradicts the cut-over page. Proposed: put "not for an existing project until
  the cut-over" next to each protect step; let the dry run print.
- **A-20, medium.** The owner is asked to choose a mode for a real project and every offered answer is either warned
  against or needs something the kit does not provide. Proposed: say in EXISTING-PROJECTS which to choose on day 4
  and why; supply the container recipe or say "stop here until the first real run".
- **A-21, medium.** The kit's own pages disagree about whether it may be used on a real project, and the commands do
  not repeat the warning. Proposed: one status line at the top of the existing-project page and a one-line notice
  printed by set-up when the repository already has history.
- **A-22, medium.** Removal is described in one sentence that omits files and GitHub objects the kit made and may
  delete files that belong to the older install. Proposed: an `uninstall` listing command (print what the kit made,
  with the exact undo for each), and a page section "going back".
- **A-23, medium.** The kit's working files share names with an earlier install's, so a leftover of the earlier
  install can be taken for the kit's own. Proposed: refuse when the kit's working folders holds anything the kit did
  not write (check for the kit's own marker file) and say which to move.
- **A-24, medium.** The kit shares label, branch and trailer names with an earlier install and decides the collision
  once, at set-up time, silently. Proposed: show the label and template decision in the plain-words list; always use
  a distinct label on an adopted project.
- **A-25, medium.** The kit hands approved work to an old queue by label without knowing that queue's own admission
  rule. Proposed: say plainly "while the old process lands, kit changes are merged by you by hand"; remove the label
  hand-off or ask for the queue's rule.
- **A-26, small.** The page promises a manual merge that the protection the kit sets does not allow. Proposed:
  reword, or leave the owner's account in the push list.
- **A-27, small.** A refusal says to run set-up again without naming the answer that was missing. Proposed: "run
  set-up again and answer y to 'Send the settings to GitHub now'".
- **A-28, small.** Set-up reports a harmless non-event as if it were a problem and does not warn when its formatter
  cannot run. Proposed: drop the .gitignore line; if `format_cmd` cannot run, say "your formatter did not run; the
  new files may fail your format check".

## A very large project with its own rules, hooks and deploys

- **B-01, serious.** The kit's agent guard blocks only repository and credential-file abuse and lets any command for
  cloud, deployment, container or compute-fleet tools through, and gives a non-technical owner no list to add them
  to. Proposed: At set-up on an existing project, scan for cloud and deploy tooling (cloud CLI names in scripts,
  buildspec/Dockerfile/CDK files, `.aws` use) and ask "may an agent ever run these?"; write a deny list setting
  (`deny_commands`, plain words) and ship a default that blocks the common cloud mutating verbs in practice mode.
- **B-02, serious.** The kit never asks whether a merge to the main branch itself deploys, and its release stage
  assumes main is only a staging branch, so an owner can approve a "merge" that silently changes production.
  Proposed: A set-up question for existing projects, "When something is merged to main, does anything build or
  deploy by itself (a build service, a hosting service, a pipeline)? yes/no/not sure", with "yes" or "not sure"
  setting `lander: old` and making the cut-over refuse at a new step 9 until the owner records either (a) the
  trigger is switched to a branch the kit controls, or (b) a named person watches each landing. Add a page section
  "Does a merge deploy?" and detect obvious signs (buildspec*.yml, `.github/workflows` with deploy steps,
  `amplify.yml`, `vercel.json`, `Procfile`) to ask the question pointedly.
- **B-03, serious.** The kit never tells an owner that emergency stops and verification rules built as hooks on the
  old agent tool do not govern the kit's own merge job, and offers no equivalent stop for the owner to rely on
  beyond a halt file. Proposed: At adoption, when `.claude/settings.json` hooks or a kill-switch file exist, print
  "These stops in your old process will NOT stop Kilburn's merges: [list]. Your stop is `factory halt`; check it
  works: ..." and put the sentence on the cut-over page.
- **B-04, serious.** The kit lets an owner choose its unsealed "practice" mode for a real, existing project with a
  one-key default and only warns after the fact. Proposed: When set-up has detected an existing project with commits
  and recognisable cloud/deploy files (or any remote the owner doesn't call a throwaway), make the practice question
  default to nothing and refuse practice unless the owner types the repository name back.
- **B-05, medium.** The kit never tells an owner that a project's existing agent instruction file, settings and
  hooks are loaded by every agent the kit starts, and does not check for them or offer a way to keep them out of the
  kit's agents. Proposed: Doctor and set-up list the instruction files, hooks and tool settings the agents will load
  (counts and sizes, for example "N hooks, the size of the rules, N tool servers"), and set-up offers one of: run
  agents with project settings excluded (`--setting-sources user` with only the kit's own), or approve each old rule
  file for kit agents; document `rules_decision` with an example file.
- **B-06, serious.** Where a project's own agent rules demand records or approvals in paths the kit forbids its
  agents to write, the kit's cards stall without the owner being told the two rule sets collide. Proposed: When an
  instruction file or hook is found, run a "collision check" at set-up: list the project's hooks that exit non-zero
  and the paths they require, compare with the kit's closed folders, and say "these cannot both be satisfied:
  choose".
- **B-07, serious.** The kit runs one of its two model tools with no action guard and tells the owner so in one
  generic line, without connecting it to the project's own destructive reach. Proposed: When the project has
  cloud/deploy tooling, make that doctor line a PROBLEM for the Codex side and require real mode (container) for the
  reviewer, or the reviewer reads and never executes.
- **B-08, serious.** The kit's agent guard protects a short list of credential files by name, so any other secret
  location in the owner's home or sibling projects is readable by absolute path, and its secret scanner lacks
  several common key shapes. Proposed: Treat everything outside the agent's own worktree and temp folders as
  unreadable (not only named secret files); extend the built-in secret list with the common cloud and database token
  shapes; run the project's own secret scan command (`secret_cmd`) by default when one is found.
- **B-09, medium.** The kit's tool hook grants permission for everything it does not refuse, so a project's own
  carefully built allow and deny settings are silently overridden for the kit's agents. Proposed: Say so in
  docs/CODEX.md-style page for Claude ("Your .claude/settings.json permissions stop applying to kit agents"); doctor
  prints the project's allow rules that the kit's hook would now override.
- **B-10, medium.** The kit reports its tool guard as on without ever proving it blocks a known-bad call in the real
  project folder with the project's own hooks present. Proposed: `doctor` starts the secondary tool once in a
  scratch worktree with a prompt that tries one forbidden command and reports PROBLEM if it was not stopped by the
  kit's hook.
- **B-11, medium.** The kit silently replaces the project's own git hooks with its own branch-name hook for agent
  commits, and never lists what the displaced hooks used to enforce. Proposed: Adopt lists every hook script found
  (`.husky`, `.githooks`, `core.hooksPath`, `.pre-commit-config.yaml`), says "these will not run for Kilburn's
  agents", and offers to record each as a `project_checks` entry so the kit's gate runs it.
- **B-12, medium.** The kit does not warn that a project's mandatory bookkeeping files and generated documents are
  written by agents' hooks or by scheduled jobs that the kit's agents are forbidden to touch or that will dirty
  their work areas. Proposed: Adopt records "files the old process requires agents to update" (from the instruction
  file's own words, listed for the owner to confirm) and offers: freeze them (`frozen_docs`), or declare them
  generated.
- **B-13, medium.** The kit makes a full checkout for every task and review without warning an owner how much disk
  and time a very large repository costs, or offering a partial checkout. Proposed: Doctor prints "each work area is
  about X GB; with N running you need Y GB free" and warns below a margin; offer sparse checkout of the task's paths
  for builders.
- **B-14, medium.** Set-up proves and adopt re-proves the test command by running the whole suite from fresh copies
  several times with no estimate of cost, and its description of what it found can name an irrelevant file.
  Proposed: Print "this will run your tests N times; on a project this size expect about X" using the map's file
  count and ask before the first run; show the whole list of build files it found, not the first.
- **B-15, small.** A guide step tells the owner to run a command whose dry run is refused for exactly their kind of
  project. Proposed: Let `protect` without `--apply` always print what it would set; refuse only `--apply`; fix the
  guide text for existing projects.
- **B-16, medium.** For an existing project the kit's set-up silently defaults to "nothing is protected" for the
  files that matter most and only mentions it in a later to-do list. Proposed: Ask it at the keyboard, pre-filled
  from what the scan found (build and deploy files, instruction files, hooks), and require an explicit "none" to
  leave it empty.
- **B-17, medium.** The kit's cut-over assumes the old way is a program with open pull requests and gives no help to
  a non-technical owner who must stop a set of long-lived chat sessions and scheduled tasks. Proposed: Add a
  cut-over page "Stopping the old way" with: list the scheduled tasks and chats, what to say in each to stop, and a
  way for the kit to see "pushes to main by someone other than the lander in the last hour".
- **B-18, medium.** "Observe mode" restricts only the kit's landing, yet its wording tells the owner the kit does
  nothing of consequence while its agents run with full guard exposure. Proposed: State on the status page and in
  the doc what observe mode does not restrict (agent runs, pushes to task branches, review runs of PR code).
- **B-19, medium.** On a project that already has its own instruction file the kit installs its flow skills into the
  owner's shared user folders with generic "read at every job" descriptions, where unrelated old and new sessions
  can load them. Proposed: Install them into a per-project folder the kit's agents are pointed at (e.g. via the
  skills pasted in the prompt, which it already does, agents.py:78-88), not into the user's shared folder; or give
  them descriptions that name the factory run.
- **B-20, medium.** The kit's health check never reports on the old agent rules, hooks, tool settings or deployment
  triggers that its agents will meet. Proposed: See B-05, B-11, B-02: doctor prints a "what the old way still does"
  block.
- **B-21, medium.** The kit has no uninstall command and its removal page lists only some of what it leaves in the
  project, the owner's home folders and the hosting service. Proposed: `factory uninstall` (dry run by default) that
  lists and removes, with the exact `gh` commands for labels/issue/branch, and a FAQ section "everything it leaves".
- **B-22, small.** The kit's hand-over command cannot import what an existing project's old chats know and renames
  the conversation the owner names, so the "start fresh from the old chats" path ends in an empty page. Proposed:
  `handover start` accepts the short name; for an adopting project, offer a one-time "summarise the old chat into
  the requirement" instruction rather than an empty hand-over.
- **B-23, small.** A shortcut command writes settings for a new project into an existing project without detecting
  or saying so, skipping the safe "observe" start. Proposed: `init` refuses when main has commits and says "this
  looks like an existing project: run set-up".
- **B-24, small.** Set-up refuses the owner's own login as approver with a message that calls it an AI account
  without saying why. Proposed: Say "in practice mode your login is also the account that lands work, so approve
  under a different name".
- **B-25, small.** The set-up questions an owner is told to expect differ from the questions asked, and an owner's
  natural "n" is refused three times and ends the run. Proposed: Accept `n`/"no" on that screen as "go on", list
  every question on the page.
- **B-26, small.** The map reports areas it cannot split but nothing says how planning, specs and builders treat a
  task inside such an area. Proposed: One sentence per such area in `map show`: "tasks here get the file list only"
  or "plans here are refused until split".
- **B-27, small.** The map offers no way to mark folders that are the old process's tooling or scratch material as
  out of the product, so plans may target paths the kit forbids its builders to edit. Proposed: `map_ignore` setting
  asked at set-up with the largest folders listed; plan check refuses tasks in closed folders with a plain reason.
- **B-28, small.** The kit's strongest caution ("not for real projects yet") appears on one page while every command
  runs on a real project without mention of it. Proposed: Print it once at set-up on a project with a non-throwaway
  remote and require typing the word.

## The owner's computer: old sessions, sign-ins and settings

- **C-01, medium.** The guides assume a terminal and never tell an app user where the first message goes or that it
  must start a fresh conversation. Proposed: one short page "Starting fresh on a computer that already has sessions"
  (checklist at the end), linked from the README's first screen; step 4 of FIRST_HOUR names both ways (terminal
  `codex`, or the Codex app: open this folder, New session, paste).
- **C-02, medium.** The owner-side skills never require a fresh conversation, so old context silently shapes the new
  process. Proposed: first line of setup.md and plan-intake.md: "Ask the owner: 'Is this a brand-new conversation?
  If you are continuing an older one, stop: open a new one and paste the same line.' Do not go on without a yes."
  Testable as skill text.
- **C-03, medium.** The first-page promise and first-page warning contradict each other for an owner with a live
  project, and the step-by-step is written for someone who creates GitHub organisations. Proposed: one paragraph at
  the top of the README: "You have a project and old chats: do A (copy), B (new chat), C (practice) first; the real
  project only after".
- **C-04, medium.** The kit never looks at the owner's own tool settings, so every inherited rule is invisible to
  both the owner and the kit. Proposed: a read-only section of `doctor` listing, per tool, the user-level
  instruction file (first line), hook count, permissions, sandbox/approval setting, user skills, and "these will /
  will not apply to factory agents" (see C-08, C-15). Plus the new page.
- **C-05, medium.** The kit writes its agents' transcripts into the owner's personal session history and never says
  so or marks them. Proposed: say it on the start-fresh page and in FIRST_HOUR step 7; better, give kit runs a
  config folder of their own (C-08 fix) so they never appear in the owner's list.
- **C-06, small.** The sign-in check starts real chat sessions in the owner's project instead of using a throw-away
  folder. Proposed: run the probe in a temp folder; use the tools' no-history options where they exist; say "doctor
  sends one test message per tool".
- **C-07, medium.** Kit sessions look like ordinary chats but belong to the runner, and nothing tells the owner to
  leave them alone. Proposed: one sentence on the start-fresh page and in `status`: "Sessions in folders ending
  `.factory/work/...` are the factory's: do not open them"; a "FACTORY RUN" first line in every prompt.
- **C-08, serious.** Agents the kit starts inherit the owner's personal rules, hooks and permissions, so an old way
  of working silently governs or blocks the new one. Proposed: give kit runs a clean config folder of their own
  (CLAUDE_CONFIG_DIR / CODEX_HOME holding only the sign-in, as real mode already does, sandbox.py:231-239); `doctor`
  prints "your user-level rules and hooks (list) will / will not apply".
- **C-09, serious.** The kit starts agents in a copy of the project that still carries the old rules, never reads
  them, and never warns that they contradict the kit's flow. Proposed: at set-up and in `doctor` print the first
  lines of any CLAUDE.md/AGENTS.md found and ask "These rules will also be read by every factory agent. Keep, move
  aside, or merge?"; at minimum a plain section in EXISTING-PROJECTS.
- **C-10, serious.** Each agent's home links every model tool's sign-in folder, not only its own. Proposed: link
  only the folder of the tool the role runs; state in FAQ/FIRST_HOUR that both subscriptions' files are reachable in
  practice mode today.
- **C-11, serious.** The check for owner credentials reachable by an agent looks at file names, so tokens stored
  inside the tools' own settings files go unseen. Proposed: scan the linked files' content with the kit's own
  secret-like test, or stop linking them (C-08 fix).
- **C-12, serious.** The kit proves a tool answers but never shows which account answered, so the wrong subscription
  can run everything unnoticed. Proposed: doctor prints account and plan per side (the tools' own status output) and
  set-up asks "is this the account you meant for building?"; FIRST_HOUR step 1 gets "run the tool's status command
  and write down which account".
- **C-13, serious.** The environment allow-list silently drops the variable that selects a Claude account and treats
  the Codex one differently in the check and in the run. Proposed: give the Claude adapter `home_env:
  CLAUDE_CONFIG_DIR`; pass the same `own_home_env` to doctor's probe; add a per-side setting
  (`models.<side>.config_dir`) and a short page "Two accounts on one computer".
- **C-14, medium.** The Mac sign-in route is documented in a notes paragraph and the check that fails does not name
  the fix. Proposed: doctor's line adds "On a Mac: run `claude setup-token` while the command-line tool shows the
  building account, then export CLAUDE_CODE_OAUTH_TOKEN"; probe with the same HOME the agents get.
- **C-15, medium.** What an agent inherits from the owner's computer depends on the mode, and neither case is
  documented. Proposed: use the same clean-folder rule in both modes (C-08 fix) and put it in one table row.
- **C-16, medium.** The kit does not say it spends the same allowance the owner chats on, and the limit message
  shows only on a GitHub page. Proposed: one sentence in FIRST_HOUR step 7 and in the page note ("this is the same
  allowance as your own Claude chats"), pointing to `factory pace slower` and `day_limit_tokens`.
- **C-17, medium.** When a same-named personal skill exists, install says "kept" and the check then reports
  everything in place. Proposed: doctor counts a foreign same-named skill as a PROBLEM ("your file X has the same
  name as a kit skill; the kit's is not in use"); install offers to move yours to `<name>.old`.
- **C-18, medium.** The skills go to a folder that every conversation on the computer reads. Proposed: prefer
  project-level for Claude even in closed mode (names are unique, collisions are not the risk); give Codex a project
  folder if the tool supports one; add an `uninstall` command removing exactly the `factory-flow-*` folders.
- **C-19, medium.** The shared-folder collision message names no versions or kit folders, accepts a downgrade
  silently, and wrongly says the install was interrupted. Proposed: "project two (folder ...) uses kit 0.4.0, this
  one 0.3.0: update this kit (`git pull` in $KIT) instead"; refuse a take-over that lowers the version unless
  `--downgrade`; no "stopped part way" on a refusal.
- **C-20, medium.** There is no guidance for running more than one project from one computer. Proposed: a short page
  "Two projects on one computer": one window set per project, per-project token variable names via the `tokens`
  setting, and a `factory env` command that prints this project's export lines.
- **C-21, small.** The records folder name is derived inconsistently and not from the full owner/name. Proposed: use
  `owner__name` for both.
- **C-22, medium.** The hand-over command exists but no owner page mentions it and its output is not shaped for
  opening a new chat in an app. Proposed: mention it on the start-fresh page; `handover start` with no name uses the
  newest; the printed prompt begins "In the Codex app: open folder <path>, New session, paste everything below."
- **C-23, medium.** The kit's guard covers only the agents it starts, and the guides do not say how an app user
  answers the app's own prompts or avoids old sessions' hooks. Proposed: state in the README "The guard applies only
  to the factory's own agents, not to chats you open yourself"; give the exact app steps (which permission mode for
  set-up, or run the commands in Terminal).
- **C-24, medium.** The only "the factory stopped" signal is written by the thing that stopped. Proposed: the runner
  starts `caffeinate -i` as a child while it runs; the page carries "last refreshed HH:MM"; a morning checklist
  (open the status page, run `factory status`, restart the two loops).
- **C-25, small.** The "not installed yet" case is decided by the folder existing, which the owner's own skills
  create. Proposed: decide by "any kit-stamped skill present".
- **C-26, small.** Agents share the owner's tool state file with the owner's own apps. Proposed: give kit runs their
  own state file (C-08 fix: copy the sign-in only).
- **C-27, small.** The pages never state in one table which role runs on which tool and so on which subscription.
  Proposed: one table on the start-fresh page: role -> tool -> your account (filled in by doctor, C-12).
