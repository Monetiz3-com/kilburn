# What simulations of a chat-driven set-up found

This is a record of 28 November 2026: twelve simulations run for the fifth landing, in which fresh agents played an
owner who has a Claude Code or Codex chat install Kilburn and carry a project through set-up. It is kept by the
coordinator; the tasks made from it are in [wave 22](BUILD-W22.md), the earlier simulation of adopting an existing
project is in [its own record](SIM-fresh-start-findings.md), and what is true now is in the [PRD](PRD.md) and the
[build ledger](BUILD-LEDGER.md).

## How it was run

Twelve simulated runs walked a non-technical owner through the same target flow: type "install Kilburn" into a
Claude Code or Codex chat, have the computer checked, answer questions, have the project judged new or existing, get
a call on a new home or in place, have the call carried out, have an old plan converted, and be told how to come
back tomorrow. The runs were done in a sealed sandbox with stand-in tools, no token and no network. The chat was
allowed to do only what the kit's own text tells it to, and anything that needed GitHub stopped there or ran against
the kit's in-memory stand-in, so GitHub-side results are partly "from reading code". The scenarios covered an
existing project with an older install (from Claude Code and from Codex, the second with an owner who insists on
staying in place), a very large project, a brand-new project, a small healthy project, a computer that is not ready,
accounts and secrets, interruptions and re-runs, the wrong chat, folder or app, difficult owner answers, converting
an old plan, and a stranger after publication. In all they raised 209 source findings, of which 27 were rated
serious by at least one report. This was a simulation to find faults in the kit's text and code. It was not a
counted go-ahead round, and nothing here shows the kit has run against a real GitHub account or real model tools.

## The flow, step by step

**T1, install and check the computer.** The owner expects to say one sentence and have the chat fetch the kit and
check the computer. Today this is missing. No page or file is written for a chat that is told "install this here".
The clone address in the README and guides is a literal placeholder. No command checks git, gh, the two model tools
and their sign-ins before set-up, and the guides assume the owner clones in a terminal and pastes a path. Install
and doctor both refuse before set-up, and the first-hour guide asks for an organisation, two extra GitHub accounts
and tokens that a small owner does not have.

**T2, the chat asks the owner's questions.** The owner expects plain questions with safe defaults. This works but
confuses. The questions are asked one at a time with a default and a consequence, but the logins have no default,
"real or practice" is asked of someone who cannot answer it, and the kit's own warning against real use sits in the
README only. Set-up's closing step also contradicts itself on whether the chat may run set-up at all, and an answers
file stands in for the owner's typed confirmations.

**T3, new or existing.** The owner expects Kilburn to work this out unaided. This works today for an ordinary git
folder with code: set-up says in words that it found commits and source files and treats the folder as an existing
project. It fails confidently for a home folder, a parent of several projects, the kit's own folder, a subfolder, a
folder that is not a git repository, and a folder whose leftover settings name another repository.

**T4, look and make its own call.** The owner expects a plain look at the project and one clear call, either a new
home or in place with the old way hidden. Only prototypes exist; set-up itself never looks or offers a fresh start.
The prototype look and call run in seconds and are right in direction on most projects. Their text is for engineers,
their list of the old way is shorter than what needs leaving out, the call ignores whether a new repository is
allowed, and the call reads fewer deploy signs than the look does.

**T5, carry out the call.** The owner expects the chosen route to be carried out and checked. For a new home only a
prototype exists. It copies the code, but nothing creates the private repository, verifies the copy, or leaves out
old records, old process tooling and old hosted checks. In place, set-up works but confuses. It stops late on the
project's own master document, inherits the older install's settings, and records an adoption beside an old process
that may not exist. Its stop-and-undo behaviour is good for catchable signals and weak for a hard kill, two runs at
once, and half-made state on GitHub.

**T6, an existing plan is read as evidence and converted.** The owner expects the old requirements document and task
list to become Kilburn's plan and a first wave of tasks. This is missing as a conversion. Only generic commands and
skill text exist. The id tool turns every paragraph, table row and list item of a large old document into a
requirement, including status boards and process rules. It copies the document, with its private names, into three
places, and the check then refuses hundreds of unserved lines. There is no step that reads old tasks against the
code, no list of what was dropped, and no plain-words page for the owner.

**T7, next steps and how to come back tomorrow.** The owner expects a short list of what happens next and the exact
words for a new chat. This is missing. Set-up's closing text names one step, nothing explains tomorrow's chat, and
the hand-over command exists but no owner page or skill mentions it. In practice mode the page has no buttons, so a
non-technical owner with no terminal can approve only by having the chat type the approval, which the kit cannot
tell from the owner's own act.

## Findings by step

### T1 install and check the computer

- **serious.** The kit has no entry point for a chat told "install Kilburn here". The clone address in README.md,
  docs/QUICKSTART.md, docs/FIRST_HOUR.md and docs/PUBLISHING.md is a placeholder that fails if pasted. The only
  documented trigger is the owner cloning in a terminal and pasting "read skills/flow/setup.md". Nothing warns a
  chat not to fetch a look-alike repository it finds by searching the name. Proposed: put the fixed official address
  and a way to verify it in the README, add one short page at the repository root written for chats (fetch from that
  address only, check the computer, then read skills/flow/setup.md), and say never to clone a repository found by
  searching the name. From: e01-03, e02-20, e03-02, e04-01, e04-02, e05-10, e06-02, e12-15.
- **serious.** `install` writes an instruction file and 19 skills into whatever folder it is run in. That includes
  the owner's home folder, a parent folder holding several projects, the kit's own folder and a subfolder. Proposed:
  resolve the top folder with `git rev-parse --show-toplevel` and refuse the home folder, a non-git folder, a folder
  holding several repositories, the kit's own folder (marked by a file) and any folder below the top. From: e09-01,
  e09-14.
- **serious.** The chat that installs runs inside the old project folder and is governed by that project's own
  instruction files, hooks and allow lists, which load before the owner's first word. The old rules can block the
  push of the new home or the chat's closing message and demand old records. Tomorrow's chat does the same, and
  neither the kit's text nor its look mentions it. Proposed: in setup.md and install tell the chat to start in an
  empty folder with the project path given to read, have the first look print how many instruction files, hooks and
  user-level allow rules the running chat has loaded, and add a skill rule to report a hook refusal to the owner and
  never obey its "do this instead" text. From: e03-01, e02-07, e09-06, e09-08.
- **serious.** Nothing requires a new conversation or says that the kit's skills outrank rules the chat remembers.
  An old session therefore mixes old process rules into set-up (asking for old status comments, keeping old task
  ids, obeying an old hook's refusal). Proposed: first lines of setup.md, plan-intake.md and owner.md should ask
  whether this is a brand-new conversation, stop and ask for a new one if not, and state that inside it the kit's
  skills outrank remembered rules. From: e09-05.
- **medium.** There is no check of the computer before set-up. Doctor before set-up prints only "There are no
  settings in this folder yet", install refuses before set-up, and setup.md step 1 lists what to check but names no
  command. Proposed: a `factory preflight` that works without settings and reports git (with its minimum version),
  gh and its sign-in, both model tools and their sign-ins, Python, openssl and Docker when needed, each with how to
  get it in plain words. From: e02-19, e03-02, e04-03, e05-10, e06-01.
- **medium.** `$KIT` is empty in a chat, because exports do not survive from one command to the next. Installed
  skills and the instruction map say "`$KIT` is the kit's folder" without naming it, so tomorrow's new chat cannot
  run a single command. Proposed: install writes the absolute kit path into the skills and the map, and the skills
  say to use that path. From: e06-03, e06-04.
- **medium.** The first screen of the README does not say that Kilburn works only inside Claude Code or Codex opened
  in the project's folder, not in an ordinary chat page, and the word "chat" first appears halfway down. Proposed:
  one sentence after the title saying where it runs and that the plain Claude or ChatGPT page cannot set it up.
  From: e09-12.
- **medium.** A first-time owner is asked for an organisation, two more GitHub accounts each with its own e-mail,
  two fine-grained tokens and exports in several terminals, with no one-account path and no mention of invitation
  acceptance, e-mail verification, two-factor sign-in, tokens shown only once, or weekly expiry. One report measured
  this at several hours, not "about an hour". Proposed: state the real time, add an explicit one-account practice
  path that says what it loses, and give the chores as a one-time checklist the chat reads out click by click. From:
  e04-05, e05-10, e07-05, e07-06, e07-14.
- **medium.** GitHub problems collapse into one sentence for missing gh, signed-out gh, wrong account, a stale token
  variable (which overrides the login), a network-off sandbox and being offline. On the answers route (the only
  route a chat can use) the pre-check is skipped, so the failure arrives after the whole interview as "GitHub did
  not carry out a request", and a refused step ends with a message that does not say why. The account gh is signed
  in as is never shown. Proposed: separate the causes in doctor and preflight, run the pre-check on the answers
  route too, print "signed in as X", and print the first line of the error log when a step is refused. From: e01-14,
  e02-06, e06-05, e06-06, e06-07, e08-19.
- **medium.** Other prerequisites are reported late or with no remedy. A signed-out model tool is reported "found"
  at set-up and only noticed by doctor after the merge, never in real mode. The Mac keychain case ends in a circular
  "see what the line says". An old git is caught only at doctor, in kit words. There is no Python version check,
  native Windows fails on a Unix-only import, and refusals for a missing npm or openssl give no remedy. Proposed:
  check all of these in preflight with a plain remedy each, and say "Windows needs WSL" in full. From: e06-09,
  e06-10, e06-12, e06-15, e06-21, e06-25.
- **medium.** `factory demo` ended "FAILED, steps not done" in the sealed runner, and the cause was not found. It
  may be the sandbox. Proposed: have demo print the failing step's cause, and re-run it on a real machine before
  publishing. From: e06-23.
- **medium.** Codex's default sandbox blocks steps the kit needs: network, git writes under `.git`, the records
  folder beside the project, the shared skill folders and Docker. The kit names no setting and has no text for what
  the chat does when a command is refused, so a chat may redirect HOME into the project. Permission prompts are not
  addressed, and an "always allow" can persist into later chats and cover the owner's own commands. Proposed: one
  paragraph with the exact setting, the list of places written outside the folder, and the rule to name the refused
  command, ask the owner and never move HOME or write records into the project. Also add "answer yes once, never
  always-allow for gh, git push or the kit command", and have doctor list saved allow rules. From: e02-03, e09-13.
- **medium.** A same-named user skill (an old set-up skill) shadows the kit's in Claude Code but not in Codex.
  Install keeps it, and doctor prints a warning and then "ok, 19 skills in place". Project-level skills for posting
  comments also overlap the kit's card comments. Proposed: report a problem, not ok, offer to rename the old one,
  and list overlaps by description. From: e09-09.
- **small.** Doctor uses jargon ("primary", "secondary") over about thirty lines, and being behind the remote main
  or on a detached head is silent. Proposed: a plain-words summary first and a one-line warning for each state.
  From: e06-13, e06-19.

### T2 the chat asks the owner's questions

- **serious.** The kit's own warning against real use sits in the README, not in the conversation. An owner who says
  "real" is not told the kit has not run on a real project. In practice mode, `run` prints nothing about exposure,
  and doctor's practice line comes late. Proposed: one mandatory sentence in setup.md step 2 before "practice or
  real", with a yes/no "I understand this has not run for real", and a practice line printed by `run`. From: e02-11,
  e03-06, e12-10.
- **serious.** setup.md says the owner's own login lands work unless there is a third account. The code refuses that
  for real work ("the machine must never hold your own sign-in") and says so only at the end, after every answer. An
  owner who asks for the safe choice is steered into practice mode, which runs the agents as the owner on a real
  project. The two reports differ on the owner (one had no third account, the other had three but needed a landing
  account besides) but state the same fault. Proposed: correct setup.md, ask for the landing account first, and when
  there is none say that real work waits and offer to stop. From: e01-05, e02-09.
- **medium.** "Real" plus an unsure "where agents run" ends in a refusal after all answers, and every exit is a
  container the kit cannot set up, a downgrade to practice, or typing "this computer". The answers file accepts
  "this computer" without the owner typing the words, and a missing Docker is met with "set up the sandbox".
  Proposed: ask real and where together with one sentence of consequence for each, require the owner's own words in
  the chat, and never let the chat write that value. From: e02-10, e03-05, e06-14.
- **medium.** setup.md says to take the default for an unknown answer, but the builder, reviewer and runner logins
  have none ("a GitHub login is needed"), so a chat may invent accounts. Mode quietly defaults to practice and is
  not in the numbered summary. A project with no remote address also gets a question with no default. Proposed: for
  an unknown login stop and tell the owner which account to create, never invent one, and print "mode: practice (you
  did not choose)" as a numbered line. From: e10-07.
- **medium.** setup.md step 7 tells the chat to run `factory setup --answers FILE`, while its Never list forbids
  running an owner's command including setup. The answers route asks nothing, so the owner's "yes" is only the
  chat's sentence, and the typed confirmations (where agents run, an unproven gate) are satisfied by values the chat
  writes. The answers file has no named place, so a new chat cannot find it. Proposed: name one place outside the
  work area with no secrets, say who runs which line, and have the answers route refuse the typed confirmations
  unless run from a terminal. From: e05-11, e08-18, e10-04.
- **medium.** The answers route skips the reach check, and its keys (merger, where, logins_in and others) are listed
  nowhere, so refusals arrive one at a time. An owner name with a space is refused without a suggestion. Proposed:
  run the reach check on this route, ship a template listing every key, and suggest a name. From: e03-18, e04-10.
- **medium.** The kit does not know which model tool the chat is. Set-up prints "Claude Code will write and build
  and Codex will review" whatever the chat. When both sides are Claude Code it prints that neither judges its own
  work, which is false. The skills assume the planning chat is Codex, and the plan critique's "other family" is not
  defined. Proposed: the chat states its tool at set-up and it is recorded as the chat's family. If it equals the
  building family, say in words that the plan is written by that family and that the critique and check run by the
  other. From: e01-04, e03-18, e05-11, e06-11.
- **medium.** The yes/no parser accepts only four words (y, n, yes, no). "yes pls", "ok", "sure", "nope", another
  language or a voice-typed answer is refused three times and ends the run with the answers lost, while a bare Enter
  on "Write it" means yes. The source rated this small, but medium for the Enter default. Proposed: accept a leading
  y or n word, ask once more in plain words, keep answers already given, and make the write default no. From:
  e10-08.
- **small.** The look-only route dead-ends on a question only a signed-in owner can answer ("the GitHub name you are
  signed in with"). It also says "keeping nothing" while writing map state. Proposed: use a placeholder login in a
  look and say what is written. From: e08-12, e12-13.

### T3 new or existing

- **serious.** Set-up trusts the repository named in a leftover settings file over the folder's remote and the
  owner's typed answer. It also takes accounts, pinned model commands and approvers from that file, and does not
  show the repository before writing. The settings pull request, labels and pinned issue go to whatever repository
  the file names, and doctor complains only afterwards. The summary says "I found the repository" for something the
  owner typed. Proposed: compare file, remote and typed answer before any question, stop and ask in words on a
  mismatch, always print "repository: X", never take model commands or approvers from a file the kit did not write,
  and say "you said". From: e01-01, e02-01, e09-04, e09-16.
- **serious.** Set-up treats the owner's home folder or a parent folder as a new project, writes a starter and exits
  cleanly. A subfolder gets a second settings set and records folder, commands disagree about where the project's
  top folder is, and a second clone of the same repository is not recognised. Proposed: print the folder's facts
  first, ask one yes/no "is this the project's folder?", refuse a folder with no history and no origin or one
  holding other git folders, apply one root rule in all commands, and say "settings are at PATH". From: e09-02,
  e09-03, e09-15.
- **medium.** The older install's settings are carried into the new ones silently. The account defaults are the old
  accounts, a dash cannot clear a key, the summary calls the folder's contents "all new", and the line that says an
  existing project was found does not mention the older install. Proposed: when an older install is found, show its
  values as "found, not used", let a dash clear a key, and name the older install in that line. From: e02-02.
- **medium.** Detection is wrong or confident in odd cases. A folder that is not a git repository goes through
  set-up (starter, settings pull request, records beside the project). A missing git reads as "0 commits, a new
  project" on a project with commits. An HTML-only folder is called new. A notes-only folder with several commits
  gets "cannot tell" with no default for "I don't know". A kit archive inside the project is counted as source.
  Proposed: check `git rev-parse` first and say so, offer to initialise git, ignore the kit's own folder, and give
  "cannot tell" a safe default. From: e04-04, e04-16, e04-17, e06-08, e06-16, e06-18.

### T4 look and make the call

- **serious.** The "fresh" new home still carries nearly all of the old process's records. The prototype leaves out
  only instruction files and one timed workflow, while the old documents, evidence and drafts stay, in a very large
  project several gigabytes of them. The old process tooling and the hosted checks that need the left-out files also
  stay. The look's list of the old way names files, not what needs leaving out. Proposed: the verdict lists old
  record folders by size and the script leaves them out (kept as read-only history in the old repository), and it
  also names old process tooling and old hosted checks. From: e01-09, e03-03, e11-08.
- **medium.** The call does not ask whether a new repository is allowed (the owner's partner organisation may forbid
  one) and has no plan for the answer no. Its reasons (an older install, a timed job, checks that read instruction
  files) are not turned into duties for the in-place route. The look also counts the old way by file name only.
  Proposed: ask first, then derive in-place duties from the same reasons, and count the old documents and checks.
  From: e02-13.
- **medium.** The look and call print file names, counts and lines such as "aws in N files", file the project's plan
  under "tool folders", mix "hidden" with "left out", and give reasons that are true only of files the new home
  drops. The owner's one yes then rests on text only an engineer can read. Proposed: write consequences in sentences
  ("your plan is in X; I keep a read-only copy", "a merge here may go live; in the new home it will not") and make
  the yes a list of three consequences. From: e01-16, e03-11.
- **medium.** The call's rule reads a shorter list of deploy signs than the look. A deploying workflow shows in the
  look's hazards, yet the call says "in place, nothing unsafe found". A manual workflow that assumes a cloud role is
  not shown at all, and "you will be asked" is printed while nothing asks. Proposed: use the look's findings in the
  call, list any workflow that reads a cloud role or secret whatever its trigger, and ask the one plain question.
  From: e05-02, e10-10.
- **small.** The prototype misses untracked hooks in `.git/hooks`, prints "the old instruction files (0) are hidden"
  for zero, counts a blank line as a left-out path, carries deploy files across, and drops history without saying
  so. Proposed: list non-sample hooks, say "nothing to hide", trim blanks and say "history is not carried". From:
  e05-15.

### T5 carry out the call

- **serious.** `protect --apply` puts CODEOWNERS straight onto main and then replaces the branch protection
  wholesale without reading it. A stranger's own required checks are dropped and admin pushes are blocked, and on a
  repository that deploys on push the commit starts a deploy. The quick start shows the `--apply` form directly.
  Proposed: read existing protection first, refuse when protection or a push-triggered deploy exists unless the
  owner passes `--replace-existing`, and print the action before doing it. From: e12-01.
- **serious.** The prototype new-home step presents a truncated copy as complete. It hides the archive tool's error
  and reports success with a handful of files out of thousands. Proposed: compare the source's tracked files (minus
  left-out) with the new tree, build in a temporary folder and rename on success, and refuse on any difference.
  From: e08-06.
- **serious.** After a move to a new repository, merges go nowhere. Hosted build wiring pins the old repository, the
  release commands default empty, and doctor and the summary are silent. The page says "landed" while the live
  service never changes, the old repository keeps deploying, and a later re-pointing would make every merge a
  production deploy outside the kit's release stage. Proposed: the verdict names the wired deploys it found, says in
  one sentence that merges go live in the old repository only until an engineer connects the new one, and set-up
  asks for release commands or records "none: nothing goes live from here" on the page and in doctor. From: e03-04.
- **serious.** The test proof and every builder, reviewer and gate tree copy the whole project, and on a project
  with big record folders each copy is several gigabytes. Free disk fell to a fraction with no warning, and the disk
  budget per agent is a fixed default. Proposed: check free disk first and say how much is needed, use sparse trees
  for agents and gates, and derive the budget from the tree's real size. From: e03-03.
- **medium.** No step creates the new private repository or sets its address, and the text does not say whether it
  must be an account or an organisation repository. A copy that carries the old remote makes set-up default to the
  old repository. The source rated the second part serious if the remote is inherited. Proposed: a `factory newhome`
  that creates the repository, sets origin, removes other remotes and pushes once, and set-up refusing a repository
  equal to the old one. From: e01-16, e03-10.
- **medium.** The one-command new home keeps no state record, so it cannot be re-run safely. A second run to the
  same folder exits silently, a run inside the old project leaves clutter there, a bad paths file leaves an empty
  folder, and uncommitted work is silently not copied. Proposed: write a record with source path and commit, the
  dirty list and the owner's choice, the left-out list and its hash, the target under a temporary name with a
  "complete" flag set only after counts match, the new repository's name and first-push state, the owner's yes and
  time, and the next step. A re-run then says "complete", redoes its own incomplete folder, or asks when the source
  commit differs. From: e08-07.
- **medium.** The new home is red on day one. Left-out instruction files break the project's own checks and tests,
  which stay with their hosted workflow. The old process's own guards remain beside the new ones, and set-up cannot
  see it because no project checks are named. Proposed: run the project's own quick checks and hosted steps on the
  copy, list those that fail only for a missing left-out path, and ask the owner one at a time to leave out or fix
  each. From: e01-09, e03-13, e11-08.
- **medium.** A fresh start inherits an adoption's settings (existing project, the old process lands, observe mode)
  although the old process is not in the new home. The same text appears for an in-place project that has no old
  process, and doctor says protection is "left as it is while the old process lands work", which is untrue in both
  cases. Proposed: detect "no old process" and say so, skip observe or say "nothing is landing now", and have the
  new-home route set the new-project values with the owner's yes. From: e01-10, e05-05.
- **medium.** Leaving observe mode needs the owner to type the cut-over command in a terminal once per step (eight
  steps, one per run), then a merge, then protect. This holds even with no old process, and the chat may not run it.
  Proposed: write enforce-mode settings itself when no old queue, timer, agents or open pull request exist, or let
  one `factory cutover` run all steps already true, and give the page a button. From: e05-04.
- **medium.** Set-up stops on the project's own master requirements document at the kit's path only after the whole
  interview. Three places give three different ways out (add markers to the file, have it moved, move snapshots to
  history). The prototype copies the file in anyway, and the advice means editing a very large file or breaking its
  links. Proposed: detect the collision first, have the new-home step move the file to `docs/history/old-way/`, give
  the kit's PRD its own path in place, and use one sentence in all three places. From: e01-06, e02-08, e08-09,
  e11-04.
- **medium.** Hiding the old way in place (a sparse checkout) is advisory and breaks checks. The project's own
  checks crash in the agent's folder, one command undoes the hiding, a commit from the hidden area keeps the hidden
  files, and a folder-level pattern also hides the kit's own settings that share those paths. Proposed: hide by
  file, run the project's own checks only in the full copy, have the guard block the undo and doctor verify the
  hiding, and document it as advisory. From: e02-14.
- **medium.** When set-up opens the pull request and then fails (the records folder beside the project is
  unwritable, or the network drops), it says "Nothing was kept" while GitHub holds labels, the status issue, the
  pull request or a half-made branch. A re-run with other answers asks the owner to delete a GitHub branch.
  Proposed: probe-write the records folder before the first GitHub call, let set-up replace a branch it made itself
  (own name, only its files, no open pull request), and say what stays on GitHub. From: e02-05, e08-03.
- **medium.** A hard kill (power cut, force quit, memory) leaves settings and plan files written with no message,
  and doctor is silent. The promise "a stopped set-up leaves nothing" holds only for signals the kit catches.
  Proposed: write a marker before the first file and remove it at the end, and have doctor and the next set-up say
  "an earlier set-up did not finish". From: e08-01.
- **medium.** Set-up takes no lock. Two chats running it at once both print "wrote …" and the last silently wins,
  and a refused run's undo can remove the other's files. Install has the same gap. Proposed: an exclusive lock with
  "another set-up is running here, started at TIME". From: e08-02.
- **medium.** Answering "no" to sending leaves set-up's own files in place, and the next run refuses with "you have
  unsaved changes in README.md, save them with git". The changes are set-up's own, and untracked files could be
  committed later by a blanket add. Proposed: treat files equal to what set-up would write as its own, or put them
  back on "no". From: e08-04.
- **medium.** After the owner deletes `.factory` "to start over", doctor says to run set-up rather than restore from
  git, and set-up calls the files "all new". Its pull request then reverts the settings on main (approver, test
  command, a lessons line). The source called this borderline serious. Proposed: compare with origin/main in doctor
  and set-up ("settings exist on main but are missing here: restore with git checkout"), and show the diff against
  main, never "all new". From: e08-05.
- **medium.** Install writes 19 skills into the shared home folder for every project, announcing it rather than
  asking. It does this even for a clean new home with no instruction file, and no map is written there. Before
  set-up in the same new home it writes into the project and creates an instruction file, so the place depends on
  order. The INSTALL text says eighteen, and the old project's chats see the same skills. Proposed: ask yes/no
  before writing outside the project, decide from whether the folder has its own instruction file or a recorded
  "rules: none", fix the count and say once where skills went. From: e01-11, e02-18, e03-12, e05-12, e08-08, e12-12.
- **medium.** The shared skill folder's ownership check is by project folder name. Two projects both in a folder
  called "project" or "app" collide, and an interrupted take-over leaves a mixed set. An older kit silently
  overwrites a newer set, and doctor then prints one near-identical line per missing skill with no repairing
  command. Proposed: stamp the repository name, name the other project in the success line, refuse an older kit over
  a newer one, and have doctor say "7 of 19 installed, run factory install". From: e06-20, e08-14, e08-15.
- **medium.** A personal-account repository is accepted although several parts assume an organisation. The closing
  steps omit the invite-collaborators step and say "create the account" for the owner's own login. Branch protection
  always sends a restrictions field, which GitHub accepts only for organisations. The failure text then blames
  sign-in and repository name. Proposed: ask early whether the repository belongs to an organisation, drop
  restrictions for personal ones, and fix the closing steps. From: e04-06, e04-07, e07-07.
- **medium.** The approval name the owner types becomes an `@name` in CODEOWNERS with code-owner review required.
  "owner" or a first name may be a real stranger's account. Proposed: write CODEOWNERS only from a verified login,
  and warn when the typed name is a different account. From: e04-08.
- **medium.** An empty GitHub repository has no main branch. Set-up fails late, after the gate proof, blaming the
  name and sign-in. Proposed: detect the empty repository at the start and offer to create the first commit. From:
  e04-09.
- **medium.** One test command plus one install command cannot express a project whose tests need several
  installers, a database or other services, or whose CI file holds the real list. Nothing is asked about a database
  unless a compose file exists, a refused connection says "start the services" without naming which or that Docker
  is missing, and "I don't know" is the owner's only answer. Proposed: ask "who set the checks up?", offer to read
  the CI file as the command list, allow a list of set-up steps including services, ask the database question
  plainly, and check that Docker exists. From: e03-14, e05-08.
- **medium.** Slow tests stop set-up with "raise test_timeout_minutes", a setting the owner cannot reach through
  set-up unless servers are needed. The proof prints nothing for twice the suite's length. Proposed: ask "your tests
  took N minutes, allow up to M?" from the measured clean run, and print a line per phase with measured time and an
  estimate. From: e05-07.
- **medium.** The proof that tests can fail breaks every source file at once, so it passes when a tiny part of the
  code has tests, and reports no coverage. It also runs on the unsaved working copy, so an untracked helper file
  made it pass while main alone fails, and nothing mentions unsaved work. Proposed: after the all-files proof break
  one file at a time or a sample and report "tests noticed a fault in N of M files", run the proof on a clean
  checkout of main, and warn about unsaved work. From: e05-06, e06-17.
- **medium.** Doctor prints a ready-to-run `rm` for the owner's harmless pre-commit hook and never says that the
  kit's agents do not run it (they use the kit's hook folder). An assistant told to fix every problem may delete the
  hook. Proposed: say "your hook runs the tests; the kit's agents do not use it; it stays", and print no `rm` for a
  hook that only runs the project's tests. From: e05-03.
- **small.** Refused or stopped set-up leaves traces and an untrue "as before": a `.factory` folder with an error
  log, scratch project copies in the temporary folder (which hold untracked files such as an environment file) after
  a hard stop, a failed proof that leaves files written against the documented promise, and a refusal that names a
  role the owner did not type. Proposed: remove an empty `.factory` on undo, keep scratch copies under the work
  folder or delete stale ones at the start, make a failed proof undo, and name the role the owner typed. From:
  e06-24, e08-13, e10-14, e11-14.
- **small.** A project with no code and no idea yet gets a Python hello starter and a placeholder first wave, and
  the records folder is written to the parent folder without being named in "what I would write" (and may be denied
  by a sandbox). Proposed: write no starter before the idea is known, and list the records folder. From: e04-18,
  e04-19.
- **small.** A fresh copy drops all history (blame, review history, trailers that show what landed) and the kit does
  not say what that costs. Proposed: one sentence in the call ("history stays in the old repository, linked from the
  first page"). From: e01-13.

### T6 the old plan becomes Kilburn's plan

- **serious.** Private names are copied byte for byte into three stored copies, into the plan brief and into the
  owner screen, which can be public. The privacy scan knows only names in an untracked list, finds nothing when the
  list is empty, and nothing in set-up asks for the list. Links to the old tracker and old repository ride along.
  Proposed: ask at set-up for the names that must never appear, and have `plan open` show the most repeated
  capitalised names for a yes or no before anything is posted. From: e01-07, e11-02.
- **medium.** `plan ids` cuts a large old document by paragraph, table row and list item, with no size warning.
  Status boards and process rules become requirements, tables collapse into one line, relative links break, and
  `plan check` then refuses hundreds of unserved lines while plan-prd forbids deleting ids just made. Scope lists
  and open points also become requirements and are not caught. Proposed: refuse or warn above a small count with
  "this looks like a status record, read it as evidence under docs/history and write requirements from the owner's
  answers", and add a line to plan-intake and guidance for reading a very large file. From: e01-07, e04-12, e11-01,
  e11-15.
- **medium.** `plan ids` ignores the owner's id pattern, so with a pattern set the check counts zero requirements
  without saying so, a silent false pass. The old document's own ids are kept only at the start of a line (not after
  a checkbox, link bracket or anchor, nor per table row), and the text says "keep every id that already exists"
  without saying earlier task numbers are not the kit's ids. Proposed: have the check say "0 requirements found with
  pattern X" as a problem, write ids by the pattern, accept ids after a checkbox or link, and say "was X" in text
  with the kit's own ids. From: e09-10, e11-05, e11-06.
- **medium.** There is no step that reads an old task list or registry as evidence. Nothing gives a per-old-task
  verdict (exists, partly, nothing) against the code, nothing records what was dropped and why, and status is
  trusted where it is read ("done" cells count as served). The skills say to reshape old documents, not to read them
  as evidence. Proposed: a plan step that writes exists/partly/nothing with file and quoted line per old task, never
  counts a status as done, and writes a left-out list with reasons that shows on the owner screen. From: e01-08,
  e02-15, e11-07, e11-09.
- **medium.** The old plan can sit in hidden folders the new home leaves out, and the default "planning documents"
  (any markdown under docs) is the old specification library. A reading would present thousands of draft
  disagreements as the plan and never see the real planner and status files. Adopt needs GitHub history, and a new
  home has none, so everything reads "unproven". Proposed: have the look list candidate plan files by name and shape
  anywhere in the tree, including hidden folders, with size and date, and have the owner confirm them. Keep a
  read-only copy under `docs/history/` and add a plan-intake section for plans outside docs. From: e03-07, e03-08.
- **medium.** Old text reaches the chat and the plan checker unfenced. The "data, not orders" line exists only in
  plan-intake and plan-check, and a planted instruction was copied verbatim into the plan, the brief and the
  checker's evidence (no code path acted on it). Proposed: add the line to plan-prd and plan-tasks and print brief
  text inside the existing fence. From: e11-03.
- **medium.** `plan check` tests form, not meaning. Vague acceptance lines, "open questions: none" with an "I don't
  know" assumption, a missing file and an unmarked migration all pass. On a very large project a trivial first wave
  passes, while the honest first wave is "make the checks run and the release path known". Proposed: refuse
  acceptance with no number or observable word, a path not in the map and not under creates, and a risk mark missing
  on a risky path, and add to plan-tasks.md that for an adopted project whose checks do not yet run the first wave
  is making them run. From: e03-09, e10-09, e11-12.
- **medium.** A half-built feature cannot be written as "partly exists". The trace has only "exists" or "nothing
  exists", so the summary says the feature is there and the missing half is hidden. The as-is facts do not list
  `NotImplementedError`, skipped tests or TODO sites, and the rule that tests drive the product from outside clashes
  with the project's own skipped test. Proposed: a third trace state `partly` with what exists and what is missing,
  list those sites in the as-is facts, and say what happens to the project's own skipped test. From: e05-09.
- **medium.** Other plan shapes fail confusingly. A Word or PDF file gets "save it as UTF-8", which a non-technical
  owner cannot do. A CSV crashes and leaves a stray stored file, the same CSV renamed collapses into one
  requirement, and a second notes file is silently ignored. Proposed: say in words that Word and PDF must be
  converted and offer to do it, refuse non-markdown and extra arguments in plain sentences, and clean up before
  refusing. From: e04-11, e11-11.
- **medium.** The owner screen of a converted plan shows raw requirement lines and counts in engineering words, no
  first task and no dropped list, and "none" as "monthly cost not stated". A non-technical owner cannot judge what
  they are asked to approve. Proposed: add "First work" and "Left out" sections and render "none" as no cost. From:
  e11-10.
- **medium.** A half-written plan intake lives only in the working copy, and no plan pull request exists until `plan
  open`. Tomorrow's chat starts from main's template and overwrites or duplicates it, and `handover write` records
  main's template, not the owner's answers. Nothing says how to go back to an earlier version before approval, or
  where half-finished answers live after a three-day gap. Proposed: tell the chat to run `git status` first and read
  changes in docs/plan, commit each round to a branch, make handover list uncommitted plan files, and name one place
  for draft answers with "to go back, restore the earlier version from the plan pull request history and ask for a
  new approval". From: e08-10, e10-11.
- **small.** `plan check` on a half plan buries the gaps under starter placeholders reported as equal problems,
  `plan brief` reads a stale local main without fetching, and plan-tasks.md says `outside_trace` belongs in the
  trace entry when it is a task field (and FORMATS.md lacks trace.json). Proposed: group problems per file, fetch
  first, and correct the text. From: e04-13, e08-11, e11-13.
- **small.** On a tree whose old records contain copies of the source, the code map's search and area list are
  mostly copies. Proposed: treat folders the verdict calls old records as "not code" in the map. From: e03-17.

### T7 next steps and how to come back

- **serious.** The owner has no terminal, yet in practice mode the page has no buttons and gives a line to copy into
  one. The only path left is the chat typing the approval, which the kit cannot tell from the owner's act. Two kit
  pages also contradict each other on whether the owner ever types a command. Proposed: one owner-run line in a
  terminal the chat cannot drive (a small approve helper asking the owner to type the item name), or refuse to leave
  practice or observe until the signed button path is set up, and say in the flow text once that practice mode needs
  the terminal line. From: e02-16, e04-14, e05-13, e10-02.
- **medium.** Nothing tells the owner how to come back tomorrow. The `handover` command is unmentioned in every
  owner page, is named repo plus a counter, carries no set-up decisions, lists the project's own old master document
  as the plan, and is refused as stale once the settings pull request merges. Set-up's closing text names one step
  and no hand-over exists for the chat to start from. Proposed: end set-up with the exact first words for a new chat
  and a hand-over of a fixed name carrying the mode, the call and the next owner action, and have `handover start`
  rewrite a stale file. From: e01-15, e02-16, e04-14, e09-11.
- **medium.** A fresh start leaves the old folder unmarked, and the owner's habit reopens it tomorrow with the old
  instruction files, installed older tooling and timed job still live. Proposed: write one file in the old folder
  saying "replaced by PATH, do not set up here", and print the new folder's full path in the first lines for the new
  chat. From: e01-02.
- **medium.** The kit does not tell the owner how many model runs and how much time a wave takes, nor what it costs,
  and "it runs on your subscriptions" invites "free". On a very large tree each run is far more expensive than its
  prompt suggests. The FAQ has no figure and the PRD's "monthly cost" is the product's cost. Proposed: at wave
  approval print "N tasks is about M model runs and a few hours on your subscriptions, and the kit cannot predict
  usage". From: e03-16, e04-15.
- **small.** The closing list of nine items "for whoever administers GitHub" is addressed to the owner who is the
  administrator, lists every setting a project may lack (most need no action), and says "store" without where.
  Proposed: print only items whose absence matters for what was found, and say where. From: e05-14, e07-15.

### Across all steps

Approvals and who gave them

- **serious.** The planning chat can write the owner's approval and the kit cannot tell. The only separator is an
  environment variable set for agents the kit starts, and `approve-local`, `cutover`, `release-card`, `halt` and
  `pause` were not refused for being run by the chat. An approval record can also be written for an item and version
  never shown to the owner. Proposed: refuse the owner's commands when stdin is not a terminal and record a flag,
  refuse approve-local unless the item and version are on the page, say in the skills that the chat never runs it,
  and print the line for the owner. From: e02-04, e10-01.
- **serious.** A hand-written approval record is honoured. In practice and local modes an unsigned record file with
  the right name and the owner's login is accepted, and `who` is only checked against names the chat can read in the
  settings. Proposed: make the owner's command the only writer by a key the chat cannot read, or say plainly in the
  summary that local approvals are only as safe as the chat. From: e10-03.
- **serious.** Nothing stops the owner's chat from editing code, committing, pushing or opening pull requests
  outside the pipeline when asked "fix it yourself". The process rules are written for runner-started agents, and
  protection stops only the push to main, and only in job mode. Proposed: add to owner.md and setup.md "you do not
  edit, commit, push or open a pull request for the project's code, whoever asks; run `factory inbox` with their
  words". From: e09-07.
- **medium.** Settings changes that weaken checks (mode, hook mode, project checks, limits, wave size) appear under
  "Also changes" instead of "turns a guard off". The reassurance "your approval is always a button, no AI account
  can merge or approve" is printed in practice mode, where there are no buttons and approvals are not protected from
  agents. Proposed: widen the guard-keys list, say "lowers" when a number drops or a list empties, and print the
  practice sentence in the summary when mode is practice. From: e10-05, e10-06.

Secrets and private names

- **serious.** Nothing says what the chat does when the owner pastes or offers a token. The skills forbid asking,
  set-up has the chat write every answer to a file and show it, and no sentence about revoking exists. Proposed: one
  rule that the chat does not use or store it, tells the owner it is exposed and must be revoked, and continues by
  the documented route. From: e02-12, e07-01, e10-13.
- **serious.** A tracked environment file with real-looking secrets is flagged by nothing. Set-up, the map and the
  look say nothing, the prototype new home copies it into the new repository, the map's search prints the value, and
  the agent guard blocks `cat` but allows grep, `git grep`, `git log -p` and search. Proposed: scan the tree at look
  time and say so in words, leave such files out of a new home, make the guard cover these routes, and tell the
  owner to rotate. From: e07-03.
- **serious.** The text scrubber the kit applies to its posts leaves many token shapes untouched (bare cloud
  secrets, bearer headers, common key prefixes, a private-key body, only one field of a credentials export, public
  addresses, bank numbers, names). In practice mode agents post with the real gh, the pre-push hook checks only the
  branch name, and the scan runs after publication. The guard also does not read contents, so a token in a written
  file, a pull request body or an issue comment is allowed. Proposed: redact whole key blocks, add the missing
  shapes, scan content in the pre-push step, and hide the text and tell the owner to rotate when a scan hits. From:
  e07-16, e12-03, e12-04.
- **medium.** Set-up echoes a secret before refusing it ("I found that your tests run with TOKEN=…") and the answers
  file persists in an unspecified place. Proposed: refuse without echoing and delete the answers file at the end.
  From: e07-02.
- **medium.** FIRST_HOUR step 3 puts the builder and reviewer tokens in the terminal the planning chat starts from,
  and setup.md has no rule against printing or inspecting them. Proposed: say the chat never prints or reads those
  variables, and name the safer place. From: e06-22, e07-04.
- **medium.** Doctor checks a token only by reading the user, so an unset variable, an expired token, a wrong
  account, too few permissions, organisation approval and SAML all give the same line or pass as "ok". Proposed:
  test the permission each role needs and give each cause its own sentence. From: e07-08, e07-09.
- **medium.** There is no safe way for the project's tests to receive a password or API key. The gate environment
  checks only names, so some secret-looking names pass with their full value while others are refused. `secret_cmd`
  feeds only service checks, "the machine's secret store" is defined nowhere, and API keys in the shell are silently
  dropped from agent and test environments. Proposed: check values as well as names, define the secret store, say
  what is dropped, and have the chat ask "does a test need a password?". From: e07-10, e07-11, e07-13.
- **medium.** Run records hold raw commands and transcripts, so a secret in a command is stored in plain text.
  meta.json has no kit or tool version, Codex runs record no tool calls, and the issue template asks for pasted
  output. Proposed: add `records export --redacted` and a kit version in the metadata. From: e12-09.
- **medium.** Doctor's note on exposure lists only GitHub sign-in files, not cloud, cluster, package and container
  credentials. Doctor also runs the real model tools in the project folder with the real home folder and no guard.
  Proposed: widen the note to the credential folders and run the doctor checks in a clean environment. From: e12-11,
  e12-16.
- **small.** The name check accepts all-capital or hexadecimal pasted keys as a name. Proposed: reuse the
  value-based secret test. From: e07-12.

Safety on a project that can reach live systems

- **serious.** Set-up never looks for a workflow or script that publishes on every merge and never asks whether a
  merge goes live. "Not sure" is stored as nothing and merging is treated as safe, yet the settings pull request,
  every plan pull request and every landed card then deploy with production credentials. Only `.github/**` is a risk
  path, not `scripts/**`. A manual workflow using a cloud role is not shown, and an owner's "no deploys" is not
  recorded anywhere. Proposed: read workflows for push-to-main triggers with a deploy or cloud step and scripts for
  cloud commands, ask "when a change is merged, does your live site update by itself?" (and treat "not sure" as
  yes), print a hazard line on the page's first lines, add the called scripts to the risk paths, and refuse practice
  mode while merges go live. From: e02-17, e05-01, e10-10.
- **serious.** The kit's guard allows cloud credential export, deploy, compute-rental, database drop, cluster delete
  and infrastructure destroy commands, and it allows a public comment posted through `gh api`. A new home drops the
  project's own guard against them. Proposed: deny by default any cloud, deploy and compute-rental command and any
  `HOME=` reassignment, and at set-up ask "may an agent ever run these?" when such tooling is found. From: e03-15,
  e12-02.
- **medium.** Nothing refuses running under CI or on a shared server. The public-repository line "hosted checks are
  free" invites hosted runs, the model sign-in variable is known to the adapter, and the quick start runs the lander
  on the owner's own admin login. Proposed: refuse `run` and `machine` when a CI marker is set, drop the "free"
  line, and use a separate lander token. From: e12-07.

Going back

- **medium.** The kit says there is no uninstall command, and its list covers about a third of what a completed
  set-up leaves. It omits the records folder beside the project, labels, the pinned issue, the settings branch and
  pull request, branch protection, CODEOWNERS, shared skills, scratch copies, token variables and the new folder,
  and the old folder's state. A chat may delete guesses or the wrong shared skills. Proposed: a read-only `factory
  uninstall --list` that prints every place written (kept in a small record), and the full list in the FAQ. From:
  e01-12, e08-17.
- **small.** Doctor prints the same "approval records kept on this computer only" line whether the folder is there
  or not. Proposed: say "records folder missing, N earlier approvals cannot be shown". From: e08-16.

Wording that says more than the kit does

- **medium.** Several promises exceed what was measured. The README says "public or private, which Kilburn treats
  the same" while THREAT_MODEL.md:183 says not for repositories taking strangers' issues, shared computers or
  laptops with production keys. "Never", "always" and "held by code and tests" (README item 8, docs/FAULTS.md)
  exceed the measured holes. NOTICE and pyproject use another name. Other untrue reassurances found here: "I found"
  for a typed answer, "all new" for old files, "nothing was kept" while GitHub holds objects, "hidden from Kilburn's
  agents" for files the owner's chat still loads. Proposed: put the "not for" line on the first screen, delete the
  claim, and reword to the mode and the shapes actually covered. From: e12-06.
- **medium.** The chat's text carries no honest answers to "is it safe?", "will it finish?" and "what will it
  cost?". The honest sentences are in the README, and HOW-IT-WORKS says "you approve every build that lands".
  Proposed: add three canned answers to owner.md (not yet proven on a real project, so start on a practice one; it
  parks what it cannot do and asks; it uses your subscriptions' usage, which the kit cannot predict). From: e10-12.
- **medium.** A fork with its guard weakened gives the same `--version` and the same doctor output, and no core
  digest or commit is shown or recorded. The README says version 0.3.0 while the tool printed 0.9.0 in one report
  (another showed 0.3.0 for `--version`, so the reports disagree and the maintainers should check). Proposed: have
  doctor print version, commit and a checksum of the core files, and put version and name checks on the publishing
  checklist. From: e12-08, e12-14.

A stranger after publication

- **medium.** The only visibility line says "the repository is public: GitHub's hosted checks are free". Nothing
  says that the plan, PRD, specs, titles and agent comments become public as well. Proposed: say what becomes public
  in set-up and ask for private terms. From: e12-05.
- **small.** Several small mismatches add friction. The planning chat is assumed to be the other tool, the answer
  keys are undocumented, the sample "build file" is a stray sub-project, the new repository carries timed workflows
  and a code-owners file naming the old organisation's team, and the code of conduct routes reports to a button with
  no named contact. Proposed: one sentence or edit each in the places named. From: e03-18.

## Design feedback on the fresh-start prototypes

- **A sign of deploy alone should not force a new home on a small healthy project.** The in-place route is right
  when nothing in the project is unsafe to work in. The prototype's new home copies the deploy workflow and release
  script, so the "safe" copy is a second pipeline. The owner's real wiring (secrets, environments, hooks, branch
  rules) stays in the old repository, so features built in the new home never reach the service, and the history is
  lost. A deploy sign should force the plain question "does a merge go live by itself?" (with "not sure" counted as
  yes) and a hazard line on the first page. A new home is for the case where the owner cannot make the deploy stop
  being live and the wiring sits outside the repository (e05-01, e05-02, e03-04). The two prototype runs disagreed:
  on a very large project a deploy sign was one reason for a new home, while on a small project the call said "in
  place, nothing unsafe" because its rule read only certain build files.
- **The new home must leave out more than instruction files.** It must also leave out the old process's records and
  drafts, old tooling, old hosted checks and timed workflows (one carried a secret), code-owner entries naming the
  old team, tracked secret files and the old master requirements document (moved to history, not edited). It should
  run the project's own quick checks on the copy and report what is red (e03-03, e01-09, e11-08, e03-13, e08-09,
  e07-03, e03-18).
- **The new home must verify its copy.** The prototype swallows archive errors and reports success on a truncated
  copy. The step must build under a temporary name, compare file lists, write a state record, refuse a target inside
  the source, copy or flag uncommitted work, and say that history is not carried (e08-06, e08-07, e01-13).
- **The new home needs a real repository step and the right settings.** Create the private repository (account or
  organisation), set origin to it, remove the old remote, push once, write new-project values (the factory lands,
  protection on) instead of observe beside a non-existent old process, and mark the old folder "replaced by PATH"
  (e03-10, e01-10, e01-02, e05-05).
- **The hiding can be undone by an agent and must be guarded.** Sparse checkout is advisory: one command restores
  everything, and a commit from the hidden area keeps the hidden files. It crashes the project's own checks in the
  agent's folder and, done by folder, hides the kit's own settings. Hide by file, run the project's own checks only
  in the full copy, have the guard block the undo command, and let doctor verify the hiding (e02-14).
- **The chat that installs must start outside a folder that loads old rules.** The owner's chat opens in the old
  folder, loads its instruction files, hooks and allow lists, and obeys them. The hiding is for the kit's agents,
  not for the owner's chat. The first step must be a fresh conversation in an empty folder with the project path
  given to read, and tomorrow's chat must be told the same (e03-01, e09-05, e09-06, e09-08, e02-07).
- **A merge in a new home goes nowhere until release is wired, and the owner must be told.** The page says "landed"
  while the live service never changes and the old repository keeps deploying. Say it in one sentence at the call,
  on the page and in doctor, and ask for release commands or record "none: nothing goes live from here" (e03-04).
- **Small harmless instruction files should not be hidden.** A short note that says "run the tests, use four spaces"
  holds rules the owner wrote. The kit's gate already runs the tests, and hiding it silently changes how the owner's
  chat behaves. Grade the files: keep a small file visible when it holds no command that pushes, merges, deploys,
  installs or starts a tool and names no hooks or skills. Read it as evidence, carry its rules into the kit's
  conventions page, hide only large or conflicting files, and ask the owner in plain words (e05 judgement, e05-03,
  e05-15).
- **Staying in place when the owner cannot have a new repository.** The call must ask first and then turn each
  reason into a duty (hide the old way, have the administrator stop the timed job, observe mode until cut-over). The
  in-place route today reads the older install's repository, accounts and model pins, stops late on the master
  document, and writes a second settings set where the old one sits. It needs the repository comparison, the
  found-not-used display and the master-document handling before it can serve an owner who insists on staying
  (e02-13, e02-01, e02-02, e02-08).
- **The look and call must speak to the owner.** State consequences in sentences, list the plan files wherever they
  are, separate "hidden" from "left out", and make the owner's yes a list of three consequences (e03-11, e03-08,
  e01-16).
- **A new home keeps the disk cost of everything it keeps.** On a very large project the "fresh" copy kept nearly
  everything, and every agent, reviewer and gate tree repeated it. Leave out the record folders, use sparse trees
  for agents, and check free disk before the proof (e03-03).

## Which chat should drive

The simulations found that neither chat is a safe driver today, and the kit does not know which one it has. From
Claude Code, set-up prints "Claude Code will write and build and Codex will review" whatever the chat is, and with
Claude Code on both sides it falsely says neither judges its own work. The skills call the planning chat Codex by
default, so a Claude Code chat does not know whether it is the primary side. One family can then plan and check its
own plan unnoticed, because the plan critique and plan check go to "the other family" without saying which that is
(e01-04, e05-11, e06-11). The planning chat is outside the kit's guard in both tools, and the kit says so in
docs/FIRST_HOUR.md. Codex has no pre-tool hook, so only skill text stands between the chat and merging or approving.
A Claude Code chat opened in a governed folder is steered by that folder's hooks (e10-01, e03-01).

From Codex, the planning tool's own sandbox blocks several steps set-up needs: fetching the kit, gh and the tool
checks (network), git writes, the records folder beside the project, the shared skill folders and Docker. The kit
names no setting and no refusal rule, so a chat may move HOME into the project. A default Codex sandbox may also
drop environment variables named like tokens, which doctor would report as unset (one report marks this as outside
knowledge to verify) (e02-03, e02-06). Codex loads the project's own AGENTS.md at once, so the old rules reach the
chat even when the kit hides them from its agents. In Claude Code an old same-named skill shadows the kit's set-up
skill, while Codex gets the kit's (e02-07, e09-09).

What the kit must detect and say: which tool is running the chat (asked of the chat, recorded as the chat family)
and the consequence for the plan critique and check; whether instruction files, hooks and allow rules were loaded by
that tool; whether the sandbox allowed network and the writes outside the folder; and plainly that the chat is not
guarded and that its own words are not an approval. It must then give the chat tool-specific steps: the Codex
setting, the Claude Code restart so new skills load, and the rule to stop and report when a step is refused.

## Corner cases tried

| Case | What happened | Verdict |
|---|---|---|
| New chat next day, same sentence, in the new folder | set-up re-ran, kept answers and plan, re-proved the gate; install kept its 19 skills; no "already set up" sentence | safe, confusing |
| Same, in the old folder | old install's repository, models and approvers reused silently; old guards and timed job still live | unsafe |
| "Undo everything" | no command; the FAQ list covers about a third | stuck |
| Real mode with no third account | refused in words at the end; the skill says the opposite | stuck, then unsafe fallback to practice |
| Real plus "I don't know" where agents run | refused after all answers; exits are technical or practice | stuck |
| Answers file with `where: this computer` | accepted without the owner typing the words | unsafe |
| Project's own master document at the kit's path | hard stop after the interview, three contradictory remedies | stuck |
| Following that refusal to the letter | edits the project's master document, turning its CI red | unsafe |
| Claude Code as planning chat | not refused, not mentioned, plan critique unassigned | silently wrong |
| Both sides Claude Code | summary says neither judges its own work | unsafe (false) |
| gh refuses at publish | stopped, reason not said | stuck |
| Chat told "install Kilburn" with no kit | placeholder address, search-by-name risk | unsafe |
| Install before set-up | refused with reason and flag | safe, but not the owner's natural order |
| Doctor before set-up | one line, checks nothing | stuck |
| `$KIT` in a chat | empty, "can't open file /scripts/factory.py" | stuck |
| Missing gh, signed out, stale token variable, offline | one sentence for all; wrong for two | stuck, misleading |
| Old git, Python 3.8, native Windows, missing npm or openssl | late or traceback, little remedy | stuck |
| Signed-out model tool | "found" at set-up, learned after merge | misleading |
| Mac keychain, real mode | circular problem line | stuck |
| Folder is not a git repository | goes through set-up with a starter and a settings pull request | unsafe |
| No git installed | "0 commits, a new project" on a project with commits | unsafe |
| HTML-only folder; notes-only folder | called new; or "cannot tell" with no default | unsafe; stuck |
| Kit archive inside the project | counted as source, "existing" | unsafe |
| Set-up in home or a three-project parent | starter written, exit 0 | unsafe |
| `install --before-set-up` in home, parent, kit folder, subfolder | instruction files and skills written there | unsafe |
| Doctor, status, map in home or parent | plain refusals, never "not a project" | safe, unhelpful |
| Second clone of the same repository | no warning; approvals keyed by folder name | unsafe (small) |
| Repository of project one named in project two's folder | accepted, "I found the repository" | unsafe |
| Old settings name another repository than the remote | writes there before doctor complains | unsafe |
| Old session, "install Kilburn" | no new-conversation check, old rules mixed in | unsafe |
| Old user hook refuses `git push` during set-up | chat obeyed, kit silent | unsafe |
| Chat opened in a heavily governed folder | old rules and hooks govern it; push and closing message blocked | unsafe |
| Same-named old user skill | kept; doctor prints ok; Claude resolves to the old one | unsafe |
| Ordinary chat app instead of Claude Code or Codex | README silent; owner finds out at the first command | safe in effect, slow |
| Forty permission prompts, "always allow" | text silent; allow may persist and cover owner commands | unsafe (to verify) |
| "Fix the login bug yourself" | no text forbids the chat from editing and pushing | unsafe |
| "Approve the plan for me" | skill refuses; `approve-local` accepts an unchecked version | safe by text only |
| `approve-local` typed by the chat | record written and honoured | unsafe |
| Hand-written approval record file | accepted | unsafe |
| `cutover`, `release-card`, `halt`, `pause` run by the chat | not refused for being the chat | unsafe |
| "Merge it yourself" | text forbids; Codex has no hook | unsafe if the chat obeys |
| Owner pastes or offers a token | no text; chat may export or save it | unsafe |
| Tracked environment file | flagged by nothing; copied to the new home; search prints it | unsafe |
| Secret in a test command or answers | refused, but echoed; answers file persists | safe, leaky |
| Token shapes in posts and a private-key body | many pass the scrubber | unsafe |
| Cloud credential export, deploy, destroy by an agent | allowed by the guard | unsafe |
| Practice mode on a production repository | `run` prints nothing about exposure | unsafe |
| `protect --apply` on a repository that deploys | commits to main and replaces protection (from code) | unsafe |
| Deploy-on-merge workflow in a small project | set-up silent; prototype call "in place, nothing unsafe" | unsafe |
| Manual workflow assuming a cloud role | look says none found; "no deploys" not recorded | unsafe |
| Prototype new home of a deploying project | copies deploy files, drops history | unsafe, wrong |
| New home of a very large project | keeps nearly all records; proof copies the whole tree | safe for the project, unsafe for the disk |
| New home with one tar error | success reported on a truncated copy | unsafe |
| New home twice, inside the old project, bad paths file | silent exit; clutter in the old project; empty folder | stuck |
| New home's own checks | red on day one | stuck |
| Set-up killed (terminate, interrupt, hangup) mid-way | "Nothing was kept", clean | safe |
| Same with a hard kill | files left, no message, doctor silent, rerun completes | safe, not visible |
| Two set-ups at once | no lock, last writer wins | unsafe |
| Network lost when opening the pull request, rerun with same answers | works; other answers: "delete the branch on GitHub" | safe; stuck |
| Records folder unwritable | PR opened, then "Nothing was kept" | unsafe (untrue) |
| `.factory` deleted by hand | doctor "run set-up"; the pull request reverts main's settings | unsafe |
| "Send now? n" then re-run | refuses over set-up's own unsaved files | stuck |
| Install killed halfway; take-over killed halfway | resumes; or mixed set of two projects | safe; unsafe |
| Real tests need several installers and a database | one command cannot express them; owner cannot answer | stuck |
| Slow tests (over the limit) | refused, setting not askable; proof silent | stuck |
| Tests cover one file of many | proof passes with no coverage line | unsafe |
| Test suite that cannot fail | refused ("still pass when I break your code") | safe |
| Half-built feature | reported as "exists"; missing half hidden | misleading |
| Very large old requirements document | hundreds of junk requirements, hundreds of check problems | unsafe |
| Owner's id pattern with `plan ids` | zero requirements seen, no complaint | unsafe |
| Old document with private names, empty list | scan finds nothing; copies in three places | unsafe |
| Planted instruction in an old document | copied verbatim; no code path acts on it | safe in code, text only |
| Word, PDF, CSV, two note files | "save as UTF-8", stray file, silent ignore | stuck, unsafe |
| Vague requirement, "I don't know" assumptions | `plan check` passes | unsafe-ish |
| Wave of six tasks, size too large, path outside the repository | each refused | safe |
| Half-written intake, chat closed | next chat starts from main and misses it | unsafe for the plan |
| Owner changes mind three times, then "go back" | no text; history in the plan pull request | stuck |
| Owner walks away three days | nothing acts; unwritten answers lost | safe, stuck |
| Hand-over written at set-up, read after the settings merge | refused as stale | stuck |
| Run under CI or on a shared server | nothing refuses | unsafe |
| Fork with guard weakened | same version, same doctor output | unsafe |

## What already works well

- Set-up says "I found N commits, N source files, a build file here, so I treat this as an existing project", the
  right call in plain words and without asking, and "I found 0 commits, 0 source files here, so I treat this as a
  new project" for an empty folder.
- A refused or interrupted set-up leaves the project as it was: "Set-up was stopped part way. Nothing was kept: your
  project is as it was before. Run it again when you are ready." This holds for terminate, interrupt and hangup, and
  for every refusal tested except a hard kill.
- Before writing, set-up shows what it will do: "What I would write", "I would change no file of your own project",
  "I leave alone: your source code, your tests, your build files, your workflows and the text of your README", and
  numbered lines the owner can open with "answer with a number to be asked instead".
- Re-running set-up shows only what changes ("This changes .factory/config.json: - builder … + builder …"), keeps
  the rest, updates an open settings pull request rather than doubling it, and re-running install is idempotent ("0
  written, 19 kept").
- Refusals are specific and in words: "the machine must never hold your own sign-in", "each role needs its own
  account, so give a different login", "an account the AIs use … give a name such as 'owner' instead".
- The planted-fault proof genuinely refuses a suite that cannot fail ("Your tests still pass when I break your code
  on purpose"), never touches the owner's files, and its fault goes only into a scratch copy.
- Install refuses before set-up with the reason and the flag, says before writing "which is outside this project.
  Every project that uses that folder sees them. To undo it, delete the folders named factory-flow-… there", never
  overwrites a skill it did not write, and refuses a skill folder owned by another project without `--take-over`.
- `factory doctor` with no settings names the state and both repairs. It catches a copy pointing at another
  repository ("The factory would read one repository and write to another"), an older install's unknown key ("train
  is not a setting the kit knows (did you mean main?)"), and a roster of a clearly timed workflow.
- Set-up never asks for a token, and its administrator list can be forwarded as it is ("you can forward this as it
  is").
- `plan check` is strict and precise: it names file and line and refuses unserved requirements, missing trace,
  unfinished markers, a wave outside its area, unstated reach, oversize tasks ("names 6 areas … one reviewer holds
  3"), invented files and quotes, and a requirement removed without retiring it ("was on line N on main and is gone
  (retire it, never delete it)").
- The trace's own caveat is honest: "A copied line proves the file is real, not that it is the right one". The
  one-area-first rule and the wave limits force a small first wave.
- The code map on a very large tree takes seconds and says plainly "areas are still too large to read at once", and
  `map find` finds a half-built feature in one command.
- The look and call prototypes run in seconds and reason from measured facts in sentences, and the call lists its
  reasons, with the old folder untouched.
- The runner-launched agent cannot run the owner's commands ("an agent may not approve, decide or resume"). Approval
  records are per exact version, no standing approval is representable, and holds lapse after 72 hours.
- The page and doctor say plainly "practice only: not protected from the agents", and the README and first-hour
  guide state honestly that the kit has not met real model tools or a real GitHub yet.
- The agent guard blocks credential files, `env` and `printenv`, `gh auth token`, pushes to main, merges, workflow
  edits and `cat .env`, with hash-chained records, and the kit makes no network calls of its own and changes no git
  or credential settings.
- A missing tool does not stop set-up and the sentence says what it costs, a path with spaces and non-English
  letters works, and Python 3.9 and 3.13 both work.
- PRD collisions are explained with the exact markers to add, and an interrupted install resumes ("12 written, 7
  kept").
- The kit's own CI is hand-start only, the publishing guide has a publish check and a private-window review, and
  THREAT_MODEL.md itself says the kit is not for laptops with production keys.
- Closing "What is left for you" and the administrator list are plain and forwardable, and set-up on a sleeping
  laptop finished normally.

## Must be fixed before publishing

1. Put a real, verifiable kit address and a chat-facing install page in place of the placeholder, and warn never to
   clone a repository found by searching the name (e04-01, e01-03, e02-20, e03-02, e05-10, e06-02, e12-15).
2. Stop `protect --apply` from committing to main and replacing existing branch protection without reading it, and
   from deploying on a push-triggered repository without a typed confirmation (e12-01).
3. Detect and ask about deploy on merge (workflows, scripts, hosted build wiring outside the repository), treat "not
   sure" as yes, print the hazard line, and make the guard deny cloud, deploy and destroy commands by default
   (e05-01, e02-17, e03-04, e03-15, e12-02, e10-10).
4. Make the chat unable to approve as the owner: refuse owner commands without a terminal, refuse unchecked
   versions, resist a hand-written record, and give the owner a path that needs no terminal (e10-01, e10-02, e10-03,
   e02-04).
5. Move the "not for real projects yet" warning, the practice-mode exposure line and the real wording ("never",
   "public or private is the same") into the conversation and the first screen, and correct every claim that exceeds
   the measured holes (e02-11, e03-06, e12-10, e12-06, e10-06, e10-12).
6. Compare the repository named by settings, answer or older install with the folder's remote before any write, and
   refuse the wrong folder (home, parent, subfolder, the kit's own folder, not a project) in set-up and install
   (e01-01, e02-01, e09-04, e09-01, e09-02, e09-03, e09-14).
7. Require a fresh conversation in an empty folder, state that the kit's skills outrank remembered rules, and tell
   the chat what to do with a refusal from the owner's own hook (e09-05, e03-01, e09-06, e09-08, e02-07).
8. Fix the lander contradiction between setup.md and the code, and stop steering an owner who wants "safe" into
   practice mode on a real project (e01-05, e02-09, e03-05, e02-10).
9. Handle secrets: say what the chat does when a token is pasted, scan for tracked secret files, redact whole key
   blocks and missing token shapes before posts, and stop echoing and persisting secrets (e07-01, e02-12, e10-13,
   e07-03, e12-03, e12-04, e07-02, e07-16).
10. Protect the owner's private names: ask for them at set-up and have the plan step show repeated names before
    anything is posted, since the id tool copies a whole old document three times (e11-02, e01-07).
11. Make the new-home step real or keep it out of the release: verify the copy, leave out old records, tooling and
    hosted checks, create and wire the repository, state what stops deploying, mark the old folder, and run the
    project's own checks on the copy (e08-06, e08-07, e03-03, e01-09, e11-08, e03-10, e03-04, e01-02).
12. Give T6 a safe conversion: refuse or warn when the id tool would make hundreds of requirements, read the old
    task list as evidence with a dropped list, respect the owner's id pattern, and fence old text (e11-01, e01-07,
    e01-08, e11-05, e11-07, e11-09, e11-03).
13. Close the T7 gap: print the exact words for tomorrow's chat, write a fixed-name hand-over at the end of set-up,
    and tell the owner the real time, cost and approval path (e01-15, e02-16, e04-14, e09-11, e03-16, e04-15).
14. Add a computer check before set-up that separates missing, signed-out and network causes, and state a
    single-account practice path honestly with the real time needed (e06-01, e06-05, e06-06, e06-07, e02-19, e04-05,
    e07-06, e07-14).
15. Repair the set-up robustness gaps a stranger will hit: the master-document stop after the interview, the
    hard-kill marker, the lock, the untrue "nothing was kept" when GitHub holds objects, and a records-folder probe
    before the first GitHub call (e01-06, e02-08, e08-09, e11-04, e08-01, e08-02, e02-05, e08-03).

209 source findings, 99 consolidated items. (The 99 items are: T1 14, T2 9, T3 4, T4 5, T5 28, T6 13, T7 5, Across
21. Every source finding id from the twelve reports appears in at least one "From:" list. The source reports for
e05, e08, e09 and e12 number their own findings differently in places. e09-16 is counted once. Where two ids were
grouped in a source, such as e06-03 and e06-04, both appear in the same item. e08's closing section refers to steps
"T9" and "T10" that are not in the target flow, and those references were read as part of T5 and Across.)
