# Commands

> **Kilburn**: From functional spec to finished software.

**What this page is.** It gets you every command of `factory` (`python3 scripts/factory.py`), the command line of Kilburn, grouped by the step of the process that uses it.

**Who it is for.** The engineer who wants to know exactly what a command does. In practice mode the owner types one line in a terminal for each approval; in real mode the owner clicks on the page. A chat never runs these commands: it prints the exact line and waits.

**How to find a thing.** Look the command up in the table at a glance or in the contents below; every command has the same parts in the same order: what it does, who and when, its arguments, what it prints and what can go wrong. The rules that hold for every command come first.

## Contents

- [Set up](#step-0-set-up): `demo`, `init`, `setup`, `precheck`, `doctor`, `protect`, `install`, `hidden`, `adopt`, `cutover`, `choose`, `fresh`
- [Plan](#step-1-and-c-plan): `plan`, `oldplan`, `pack`, `change`, `task-lint`, `prd-table`, `queue`
- [The runner and the cards](#steps-5-to-10-the-runner-and-the-cards): `run`, `release-card`, `pause`, `first`, `other`, `halt`, `resume`, `drill`, `practice`, `takeover`
- [The checks machine](#steps-8-and-12-the-checks-machine): `machine`, `merge-job`, `deploy-check`
- [What the owner sees and decides](#step-11-what-the-owner-sees-and-decides): `page`, `approve-local`, `status`, `health`, `summary`, `roster`, `report`, `inbox`, `pace`, `names`, `handover`, `comeback`
- [Learn](#step-13-learn): `learn`
- [Reading the code: map](#reading-the-code-map): `map`, `analysis`, `model`
- [Safety: records, review and scans](#safety-records-review-and-scans): `records`, `review-run`, `scan`, `scan-diff`
- [The kit's own upkeep](#the-kits-own-upkeep): `fragments`, `flow-table`, `publish-check`, `ceilings`

## Rules for every command

The test `tests/test_commands_doc.py` walks the command line's own parser and holds this page to it: each command, each
option and each allowed word is here, and nothing is here that the command line does not define.

Words used here (card, wave, parked, exact version, status page and the rest) are defined in [the glossary](HOW-IT-WORKS.md#glossary); the
steps (0, 1a to 13, 12b and C) are the rows of the table in [the Master PRD](program/PRD.md#the-flow).

In the first hour the planning tool runs the commands and the owner presses buttons on the page (see
[FIRST_HOUR.md](FIRST_HOUR.md)).

- **Exit status.** `0`: it did its work and found nothing wrong. `1`: it refused, or it checked and found problems
  (the reasons are printed). `2`: the command line itself is wrong (an unknown command or option); the usage is printed.
- **A refusal** goes to the error output and starts `refused: `; the lines after it give the details (a refusal for
  settings that cannot be used lists each one, and a git error is passed through as git says it). No command prints a
  traceback for a missing file or an expected fault.
- **Who runs it.** Four kinds of caller:
  - *the owner*, in their own terminal, or through the planning chat that acts as them;
  - *an agent*, a model working a card, which may run only what is marked so;
  - *the runner*, the loop `factory run` on the owner's computer;
  - *the checks machine*, the command `machine`, which tests, lands and releases.
- **The owner's commands** are `adopt`, `approve-local`, `choose`, `comeback`, `cutover`, `drill`, `first`, `halt`, `handover`, `merge-job`, `names`, `other`, `pause`, `release-card`, `resume`, `setup` and `takeover`. The approving and forward ones (approve-local, the cut-over, release-card, resume) also refuse when standard input is not a terminal, and ask the owner to type the item's name; the stopping ones (halt, pause) work from anywhere, because stopping is always safe. They refuse inside
  an agent's run (the runner marks the process), and the guard on an agent's tools refuses any command that names
  them. See [THREAT_MODEL.md](../THREAT_MODEL.md).
- **Settings.** A command that needs them loads `.factory/config.json` and refuses with "There are no settings in
  this folder yet" if it is missing, or by listing every setting that cannot be used (`scan`, `scan-diff` and the
  other file-only commands need none).
  The settings that judge a change are read from `main`. `doctor` is the one command that checks the tokens, the model tools and
  the branch protection together, and the one that runs with unusable settings.
  [SETTINGS.md](SETTINGS.md) lists them.
- **Tokens.** A command acts as one role: the runner's own sign-in, the builder's token or the merge token, each from
  the environment variable the settings name. A missing token is a refusal, never a silent skip.

## The commands at a glance

| Command | Step | Who runs it |
|---|---|---|
| `demo` | 0 | anyone |
| `init` | 0 | the owner |
| `setup` | 0 | the owner |
| `precheck` | 0 | anyone |
| `doctor` | 0 | the owner |
| `protect` | 0 | the owner |
| `install` | 0 | the owner |
| `hidden` | 0 | the owner |
| `adopt` | 0 (a half-built project) | the owner |
| `cutover` | 0 (a half-built project) | the owner |
| `choose` | 0 (real work with no container) | the owner |
| `fresh` | 0 (a project with its own past) | anyone |
| `plan` | 1 | the planning side; the owner approves |
| `oldplan` | 1 | anyone |
| `pack` | 1 | the owner |
| `change` | C | the planning side |
| `task-lint` | 1, 2 | anyone |
| `prd-table` | 1 | anyone |
| `queue` | 5 | the checks machine; the owner by hand |
| `run` | 5 to 7, 9, 10 | the owner starts it |
| `release-card` | after a park | the owner |
| `pause` | any time | the owner |
| `first` | any time | the owner |
| `other` | any time | the owner |
| `halt` | any time | the owner |
| `resume` | after a halt or a pause | the owner |
| `takeover` | after a second runner is refused | the owner |
| `drill` | any time | the owner |
| `practice` | the practice run | the owner |
| `machine` | 8, 12 | the owner starts it |
| `deploy-check` | 12b | the release script |
| `merge-job` | 12 | the owner |
| `page` | 11 | the runner, the checks machine |
| `approve-local` | 11 | the owner |
| `status` | any | the owner |
| `health` | any | the owner, the page |
| `summary` | any | the runner, the checks machine |
| `roster` | any | the owner, the page |
| `report` | 13 | the owner |
| `inbox` | 11 | the owner, an agent |
| `handover` | 11 | the owner, the planning chat |
| `comeback` | 11 | the owner |
| `pace` | 11 | the owner |
| `names` | 1 | the owner |
| `learn` | 13 | the owner |
| `map` | any | the owner, the plan check, agents |
| `analysis` | any | the owner |
| `model` | any | the owner |
| `records` | safety | the owner |
| `review-run` | safety | the owner |
| `scan` | safety | anyone, an agent |
| `scan-diff` | safety | anyone, the gate |
| `fragments` | the kit's own upkeep | anyone, the release |
| `flow-table` | the kit's own upkeep | the kit's tests |
| `publish-check` | the kit's own upkeep | the owner |
| `ceilings` | the kit's own upkeep | the kit's maintainers |

Each section below has the same parts: what it does, who runs it and when, its options, a real example, what its
exit status means and what it refuses.

---

## Step 0: set up

### `demo`

**What it does.** Walks three projects through every step of the process in plain words: a new one, a half-built one
and a mature one with a JVM build. It prints `step N of M` for each step, with no network and no model.

**Who and when.** Anyone, to watch the process before setting anything up. It takes a few minutes, and each step prints as it
finishes; the last steps, the mature project's walk, take the longest (its build tool is a stand-in, so no JVM is
needed). It does not change the folder it is run in.

**Arguments.** None.

**What it prints** (an example; the wording can differ).

```
step 1 of M: ... done
...
step M of M: ... done
every step is done
```

Exit status: `0` when every step is done.

**What can go wrong.** A copy of the kit without its `tests/` folder: the demo runs the kit's own walks, so it needs a clone, not
an installed copy. No `openssl`: the walk signs the approvals it walks through, so the demo refuses and says so. The walk writes the
owner's records itself: most steps sign them with the approval function, as the machine path believes them, and the
infrastructure step writes them with the owner's own command and its mark; it does not prove the owner's terminal and
typed name, or the key on a computer of the owner's own, and the walks read the records against the walk's own settings,
not against the store and the key that main names.

### `init`

**What it does.** Writes the minimum files of a project: `.factory/config.json`, the card template
`.github/ISSUE_TEMPLATE/factory-card.md` and the ignore lines in `.gitignore`. With `--labels` it also makes the
labels on GitHub.

**Who and when.** The owner, once, in a new project, if they prefer it to `setup`. A dry run is the default.

**Arguments.**

| Option | Meaning |
|---|---|
| `--apply` | Write the files. Without it the command prints `would write ...` and changes nothing. |
| `--labels` | Also create the factory's labels (and one per risk label) on the repository. With `--apply` they are created; without it each is listed as `would create`. |

**What it prints.**

```
$ factory init
settings are at .factory/config.json; repository: none (no GitHub address)
would write .factory/config.json
would write .github/ISSUE_TEMPLATE/factory-card.md
would write .gitignore
dry run: add --apply to write
```

Exit status: `0` after a dry run or a write.

**What can go wrong.** It says which repository it acts on, and refuses when the settings name another one than the folder's remote. With `--apply` or `--labels` it also refuses a project that already has a history of commits, and points to `setup`. `--labels` reads the repository from the settings and acts as the runner; without usable settings or a
sign-in it refuses.

### `setup`

**What it does.** The guided set-up. It asks the questions it cannot answer from the repository (which repository, the
name the owner approves under, practice or real work, the agents' accounts), shows every answer in plain words, and on
a yes writes `.factory/config.json` and the files that go with it. It then proves the test gate (the project's tests
pass as they are and fail on a planted fault) and, if asked, opens one pull request with the settings and makes the
labels and the page issue.

**Who and when.** The owner, once at the start, and again whenever an answer must change. Run again it keeps the
earlier answers as its defaults.

**Arguments.**

| Option | Meaning |
|---|---|
| `--answers FILE` | Read the answers from a JSON object (keyed by question) instead of asking. The answers that are the owner's own words are typed at a terminal and a file that holds one is refused: `mode`, `where`, `write`, `publish`, `one_family_ok`, `gates_unproven_ok`, `deploy_goes_live`, `hide_old_files`, each `keep_rule:` answer and `accounts_ok` (a file may hold `n` for the last, to stop). Every other answer gives the same result as typed. |

**What it prints** (an example; the wording can differ).

```
$ factory setup --answers answers.json
This is what will be written to .factory/config.json:
...
Tokens (never in a file): each role reads its token from the environment.
  builder      FACTORY_BUILDER_TOKEN      set
...
wrote .factory/config.json
```

Exit status: `0` when it wrote everything and every check passed, or when nothing needed to change. `1` when the
owner answered no ("nothing written") or when it found problems; their number is not the exit status.

**What can go wrong.** A set-up that stops on its own (a refusal, an error, Ctrl-C, the terminate signal) puts back every
file it wrote and says so ("Nothing in your project was kept", and what the kit keeps beside it), unless it had already made something on GitHub: then it names what stays
there, and a run again replaces the branch it made itself. A set-up that is killed (a power cut, a forced quit) cannot put
anything back: it leaves a list of the files it wrote, doctor says "an earlier set-up did not finish", and the next
set-up offers to take back those files and only those. Only one set-up or install runs in a folder at a time ("another
set-up is running here, started at ..."). A project's own file where the factory keeps its master requirements document is
said before the first question: set-up shows the two marker lines it would add to it (at the end of the file, or under a
heading the owner names, once), asks one typed yes, writes exactly those two lines through its journal and beside the
file before renaming (the file's line ends and everything else stay as they are; a refusal later takes them back) and
goes on; with no terminal it writes nothing, and a link, one marker alone, or a heading that is missing, twice or fenced
is refused. It refuses
when `--answers` cannot be read or is not a JSON object; when `.factory/config.json` is not a JSON object; when an
answer is unusable (an agent's account given as an owner, the same account in two roles, a bad pattern); when the
project's own checks would turn red from what it writes; when the test gate cannot be proved; and, for real work,
when the container the agents must run in does not work.

### `precheck`

**What it does.** Checks the computer before set-up, and says what the folder the chat started in holds. For git (with
its least version, 2.31), Python 3.9 or later, `openssl`, `npm` and Docker (the last two only when the folder has a
`package.json` or a `Dockerfile`), the GitHub tool `gh` and each model tool, it says whether it is missing, signed out or
cut off by the network, each cause with its own sentence and its own next step. It shows "signed in as X" from `gh`'s own
status (every line of it is read for the account's name, and a name is never guessed), says when a variable named `GH_TOKEN` or `GITHUB_TOKEN` wins over the login (never its value), tells a network cut
off in this chat's sandbox from a computer that is offline where the tool says which it is, and, on Windows, adds one line that is no problem: the
kit starts no agent on Windows yet and agents run inside WSL (the other checks run as on any computer). A tool that does not answer in time is said to have not answered in that many seconds, and a line that looks like a
secret is withheld and said to be withheld, neither as the network or a signed-out account. It then
counts the instruction files, hook commands and saved allow rules written in the folder and above it, measured from the
files: that is not what the chat's tool loaded, which the kit cannot see, so it asks the chat to state that count and
marks it "stated", not measured. The count is of the folder tree the chat started in, with the tool-server file of the project (`.mcp.json`); what the owner's own tool folders in the home folder load for every folder is named with its file and is not a block: the owner hears it and says go on. Not looked at: the chat tool's managed policy files in the system folder, the chat tool's commands folder, `.claude/rules` and files an instruction file imports with @, plugins' hooks and the other model tool's own hooks file. When the measured or the stated count is over a limit (the settings rows
`chat_max_instruction_files`, `chat_max_hooks` and `chat_max_allow_rules`, each with a starting value) it blocks, with one
remedy for where each file sits (in the folder: a new empty folder; above the folder: a folder that is not under it, or the owner moves or renames the named file). A settings file it could not read blocks too, and no go-on lifts that. Set-up, when the only block is the folder's own tool settings and every such file is one the project tracks, says that, says that it hides them from the factory's agents and that a chat opened in the folder runs under those hooks and rules, and asks one yes or no question in place of the typed words; settings that are not tracked files of the project keep the typed words. It needs no settings and decides nothing. Not yet shown on a real run: what each tool's
own status command prints.

**Who and when.** Anyone, at the start of a new conversation, before set-up.

**Arguments.**

| Option | Meaning |
|---|---|
| `--template` | Print the one place for the answers file (beside the project, never inside it, no secret in it), who runs which line (the chat writes the answers, the owner runs `factory setup --answers FILE`, the file is deleted when set-up ends) and a template that lists every key. It checks nothing else. |
| `--private-names NAMES` | Keep the owner's private names (a person, a company, a client, a project, a computer), comma separated, in the list the project does not track and the privacy scan reads. `none` keeps nothing; a name already kept is not kept twice. |
| `--repeated FILE` | Show, before anything is posted, every capitalised run, other word that looks like a name, link and address the file holds (the list `plan open` asks the owner to say yes to), and say that nothing is posted until the owner says yes. A name on the owner's list is refused (exit status `1`). |
| `--tool NAME` | The tool this chat is, as the chat states it: `claude` or `codex`. The kit takes it as the chat says it (never measured), records nothing, and prints the steps for that tool (a Claude Code restart so new skills load; the Codex sandbox, whose setting is not yet shown on a real run) and that the chat is not guarded and its words are not an approval. Any other word is refused. |
| `--loaded FILES,HOOKS,RULES` | How many instruction files, hook commands and allow rules the chat's tool loaded, as the chat states it: three whole numbers. Recorded as stated, not measured, and counted against the limits. |
| `--kit ADDRESS` | Only this: is the kit's own folder the repository and the commit the owner's address names (`https://raw.githubusercontent.com/OWNER/REPOSITORY/COMMIT/INSTALL-FOR-CHATS.md`, the commit as its full lowercase name)? It refuses unless `git remote get-url origin` names the same host, owner and repository (any letter case, with or without `.git`, https or ssh form), the commit is the one in the address, and every tracked file holds what that commit holds, read from the files and not from git's own check. A file git ignores or has been told to skip is named as hidden from that check and refused, and so is a changed or added file. It also refuses a clone with a second remote, a push address that differs from its fetch address, an alternates file, a hook file that is not a sample, or an origin over plain http. It says what it did not look at (git's own settings beyond those, and anything outside the folder). Anything with `<` or `>` in it is refused. It is the fetched copy checking itself, so it guards against local edits and mistakes; the plain `git rev-parse HEAD` the chat runs is the check that matters. Exit status `1` when it refuses. |
| `--kit-dev` | Only this: prints "NOT VERIFIED" and says that this copy of the kit is not a published version, for someone working on the kit itself. Given with `--kit` it is refused. |
| `--owner-says-go-on` | You, the chat, report that the owner said go on to what the owner's tool folders load everywhere. The chat types this flag and the kit does not check who said go on: it records that the chat reports it (in the project's `.factory` folder, for doctor and the status page, once set-up has made that folder). It does not lift the block for a settings file that could not be read: the owner moves or fixes that file. |

**What it prints** (an example; the wording can differ).

```
$ factory precheck
ok: git version 2.43.0
ok: gh is signed in as octo-owner.
PROBLEM (signed out): Codex is installed but not signed in. Run `codex login` in your own terminal, then run this again.
1 problem(s): fix each, then run this again.
In this folder and above it there are 2 instruction file(s), 2 hook command(s) and 3 saved allow rule(s). This is measured from the files; it is not what your tool loaded.
State how many instruction files, hooks and allow rules your tool loaded. The kit cannot see that: your count is marked "stated", not measured.
```

Exit status: `0` when the computer has no problem and the folder is under the limits, `1` when it has a problem or is blocked.

**What can go wrong.** A settings file it cannot read as JSON counts as nothing.

### `doctor`

**What it does.** Checks the whole set-up and prints one line per finding. It checks each setting in use, that each
role's token works and acts as the right account, that each model tool is installed and signed in (it sends one short
request to each), that the secret scanner is there, the isolation level, the approval store, the branch protection on
`main`, the owners file and the timers in any workflow. It also reads the project's shared git folder and says, in a
`note` line with the command that clears it, when a replace ref, a hook the kit did not put there or a local git setting
that can run a program or change what git reads is there; and when `FACTORY_GRADE_WRAPPER` is set it gives a `note` that it reads the wrapper's text here and that the grading check has not yet been run through a real container tool, and a `PROBLEM` when that text shows a mount wider than `{work}` (the root, the home folder, a parent of the project, the project or its `.git`), privileged mode, a container socket, the volumes of another container or the root user; a container run with no user named gets a `note` to run it as your own user. Nothing is printed about the wrapper when it is not set.

**Who and when.** The owner, after set-up, after any change of settings, and when something looks wrong.

**Arguments.** None.

**What it prints** (an example; the wording can differ; a project whose tokens are not set; the lines are shortened).

```
$ factory doctor
info    approval records: kept on this computer only (...), and lost with it; ...
ok      risky cards: two reviewer accounts (the second is the planning side's review)
PROBLEM The token for the builder account does not work: ... Put the right token in that variable on this computer, then run doctor again.
ok      primary model (gpt) runs codex
info    merge mode: job (the merge job merges)
NOTE    practice project: the guard stops the common mistakes of an agent ...
```

A line starts with `ok` (checked and fine), `info` (a fact, not a fault), `warn` (a risk the owner may accept),
`NOTE`, or `PROBLEM` (a fault, with what it means and what to do). Right after set-up a step that set-up has just told
the owner to take is shown as `later`, not as a problem.

Exit status: `0` when there is no `PROBLEM` line. `1` when there is at least one.

**Tokens and credentials.** For a token that does not work, `doctor` says which of five things it found, each in its own sentence: the token "has not been authorised for single sign-on"; it "is waiting for an organisation's approval, or the organisation does not allow this kind of token"; it "was not accepted" (expired or taken back, or the variable holds something else); it "is missing a permission"; or it "sees no such repository". Where GitHub's answer does not tell two causes apart, the sentence names both and guesses neither. It also prints a line that says which kit this is (version, commit and a checksum of the core files), and "The records folder is missing" when the approvals folder is gone and approvals were given.

**What can go wrong.** It does not refuse: with no settings it prints `PROBLEM There are no settings in this folder yet` and
exits `1`. It is the one command that runs with unusable settings, so that it can say what is wrong.

### `protect`

**What it does.** Sets branch protection on `main` so that the checks must pass and the last push must be approved by
another account. With `merge_mode` set to `job` (what set-up writes) it also lets only the landing account push and
applies the rules to administrators; in any other mode the restriction is off and the checks must be up to date with
`main` (`strict`). It never commits to `main`: a `CODEOWNERS` file that gives the owned paths (`.github/`, `.factory/`
and the kit's folders named in `kit_paths`) to the owners goes on a branch of its own (`factory/owners-file`) with a pull
request, or, when set-up's own pull request is still open, it says to add the file there. Before it sets anything it
reads the protection `main` has: it prints which required checks there are and what the factory's would change, and
stops unless `--replace-existing` is given. With that option everything your protection has is kept (the number of
reviews, who may dismiss or bypass, who may push, linear history, conversation resolution, branch locking and the
rest) and the factory only adds or raises: a number goes up to the larger, a rule that must be on is turned on, the
factory's checks are added to yours (a check tied to an app keeps its app), its landing account is added to the
pushers, and force pushes and deleting `main` are turned off. Each one is printed first as "now X, becomes Y"; nothing
that is not printed is changed. It also reads the rules that repository rulesets put on `main`: when there are any it
says so and lists only what the rules (read from their settings: the approvals, the checks they name) and your classic protection together still lack (a pull request before merging,
the required checks, no force pushes, no deleting); `--apply` is refused while anything is lacking, because the kit does
not edit rulesets, and it says ok when together they are complete. It does not see who may bypass a ruleset or whether it is only evaluating, and says so: check that yourself in the repository's settings, under Rules. Settings of yours that are kept but stop the factory
landing work are said in the look and by `doctor`: a locked branch, required conversation resolution, required linear
history when squash merging is switched off on the repository (the factory lands by squash merge; with it on, linear history is only noted) and a required number of approvals above what the
factory's accounts supply; `--apply` refuses until you change them or add `--keep-blocking` to say you know. Accounts
that may push besides the landing account stay, and are named: they can still land work around the factory's checks,
so remove them yourself. If the
project has a workflow that starts on a push to `main`, it says so first; it also names the workflows that may run
after another workflow or a release, which it does not read further.

**Who and when.** The owner, once the settings are on `main`, and again if protection is changed by hand.

**Arguments.**

| Option | Meaning |
|---|---|
| `--apply` | Propose `CODEOWNERS` by pull request and set the protection. Without it the command only looks: it prints the protection it would set, what `main` has now and what it would do. |
| `--json` | Print the settings as GitHub takes them (JSON), not in plain lines. |
| `--keep-blocking` | Apply although kept settings of yours (a locked branch, required conversation resolution, required linear history, a number of approvals the factory's accounts cannot supply) will stop the factory landing work. |
| `--replace-existing` | When `main` already has protection: keep everything it has, raise only what the factory needs (each change printed), and set it. Without it `--apply` stops and says what would change. It does not help against a ruleset, which `--apply` always refuses. |

**What it prints** (a dry run, in `job` mode; an example, the wording can differ). The settings are said in plain lines;
`--json` prints them as GitHub takes them.

```
$ factory protect
this protection is what the factory sets on main:
  - a change reaches main only by a pull request with 1 approving review; a new push cancels earlier approvals
  - these checks must pass: factory/scan, factory/test
  - nobody pushes to main directly but factory-merger; no force pushes, and main cannot be deleted
  - administrators are held to these rules
looked only: nothing was changed. `protect --apply` does what is said above
```

Exit status: `0` after a dry run or an applied protection.

**What can go wrong.** While the old process still lands changes (`lander` is `old` on `main`, the observe mode): it refuses and protection is left as it is; it comes at step 8 of `factory cutover`. `--apply` refuses, and changes nothing, when `main` already has protection that the factory's
would change and `--replace-existing` is not given, and when a repository ruleset covers `main` and it and your protection together still lack something (add what the printed list names to the ruleset, then run it again), and when kept settings stop the factory landing work and `--keep-blocking` is not given. It refuses when the owners file cannot be proposed (protection is
then not touched, so nothing is half done), when the settings are not usable and when the runner cannot read GitHub.
With no `owners` it warns and proposes no `CODEOWNERS`.

### `install`

**What it does.** Writes the flow skills (`skills/flow/`) and a short map into a model tool's folders, in the form that
tool reads. Each skill file ends with a line naming the kit version and the hash of what the kit wrote, which is how a
later run tells its own untouched file from one a person edited. Every file it writes goes through the project's formatter
(`format_cmd`), a skill formatted first and stamped after, so the stamp still matches what is on disk.
The kit's path on this computer is written to `.factory/kit` only, ignored by git locally from the moment it is written; the map and
the skills name that file and hold no path.

**Who and when.** The owner, once per model tool, and again after the kit is updated.

**Arguments.**

| Option | Meaning |
|---|---|
| `--tool` | Required. The tool: `claude-code` or `codex`. |
| `--take-over` | Replace the skills another project put in the shared user-level folder at a newer kit version. It is the owner's command: it is refused inside an agent's run, and it asks for a terminal and for the words `take over` typed. |
| `--before-set-up` | Install although set-up has not been run in this folder: without the project's settings it can only guess which folder (your home folder's shared skills), so it refuses without this. |
| `--force` | Replace a skill the kit wrote that a person edited. Never a file the kit did not write. |

**What it prints** (an example; the wording can differ).

```
$ factory install --tool codex
install codex: 18 written, 0 kept
```

Exit status: `0` when it finished (a run that found everything in place says `0 written`).

**What can go wrong.** An unknown tool (`unknown tool 'x' (known: claude-code, codex)`). It never touches a file the kit did not
write, nor an existing project's instruction file unless the owner has recorded the decision that opens it
(`rules_decision`). If a project check that passed before turns red after the write, it undoes everything and says so.

### `hidden`

**What it does.** `hidden sync` copies the planning side's hidden checks, which the builder must not see, from a folder
outside the repository to the checks machine, with the command in `hidden_sync_cmd`. `hidden init`, run on the checks
machine, makes the folder `hidden_checks_dir` names (empty, closed to other users) when it is not there: a named
folder that is missing stops every grade of a change that adds or fixes behaviour.

**Who and when.** The owner, or the planning side, whenever hidden checks change.

**Arguments.**

| Option | Meaning |
|---|---|
| `action` | Required: `sync` or `init`. |
| `--from DIR` | The folder to copy. The default is the setting `hidden_source_dir`. |

**What it prints.**

```
$ factory hidden sync
refused: hidden_source_dir is not set: there is nowhere to copy the hidden checks from or to. Run set-up again and give it, then run `factory hidden sync`
```

Exit status: `0` after a copy, or after the folder is made or found there (`init` says how many checks it holds). `1` on
a refusal.

**What can go wrong.** A setting that is missing; a folder that does not exist; a folder inside the repository ("the hidden
folders must be outside the repository"); a check whose text is also in the repository, since a builder can read that;
and a sync command that fails. It copies nothing in any of these cases. It never prints a check's text.

### `adopt`

**What it does.** For a half-built project: writes `.factory/as-is.json` from the repository and GitHub alone, nothing
taken from a document's own claims, and proposes it through a pull request. The file is described in [FORMATS.md](FORMATS.md#the-as-is-record-of-an-adopted-project).
From then on the factory acts only on what it created, and its gate reports without blocking until the cut-over.

**Who and when.** The owner, once, after set-up of an existing project.

**Arguments.** None.

**What it prints** (an example; the wording can differ; the pull request step needs the builder's token).

```
$ factory adopt
adopt: .factory/as-is.json written
adopt: 0 landed, 3 older commits, 0 open pull requests (0 not ours, left alone)
adopt: nothing has landed through the factory yet, so the history below is the project's own
refused: FACTORY_BUILDER_TOKEN is not set: this role cannot act on GitHub
```

Exit status: `0` when the record is written and proposed. `1` on a refusal; the record file is already written in
the example above, the pull request is the part that was refused.

**What can go wrong.** A missing builder token. It never pushes to a branch the factory did not create, and never to one
someone else opened.

### `cutover`

**What it does.** Hands landing from the old process to the factory in eight checked steps. Each step is checked
from GitHub; the factory never does the step itself. The steps, in order: the old queue is frozen; its last run has
finished; the old agents have stopped; the cut-over version is written down; the approver rule is moved to records;
the old checks are switched off in the branch protection; "the factory is the lander"; `main` is protected the way the
factory needs it.

**Who and when.** The owner, on an adopted project, once adoption is recorded. Only the old agents' open pull requests (those of the accounts named as `old_agent_accounts`) hold step 3 up; a person's open pull request does not. As advice, finish each old pull request through the old process, close it, or keep it as a person's, which the factory treats as a person's (notes only); the author account tells an agent's from a person's.

**Arguments.**

| Option | Meaning |
|---|---|
| `--step N` | The step to check. An earlier step that is not true yet refuses the request. |
| `--back` | Undo the checklist: start again from step 1, and say so on the page. Settings on `main` stay as they are. |
| `--none KIND` | Say, typed at a terminal, that the old process has no `label`, `workflow` or `agents`. A step whose setting is empty is not passed until you say this or name it in set-up. |

**What it prints** (an example; the wording can differ).

```
$ factory cutover
The way back, if anything goes wrong: run set-up again so the old process lands, merge what it proposes, put the old checks back in the branch protection, and give the old queue its label again on its changes.
cutover: step 1 done: the old queue is frozen: no change carries its label (no old queue label was named, and you said there is none: there is nothing to freeze)
```

Exit status: `0` after checking a step or undoing. `1` on a refusal.

**What can go wrong.** A step whose predecessor is not true yet (`step 5 cannot be checked: step 1 is not true yet`); a
step whose setting is empty and that you have not said has none (`no old queue label was named, and nobody has said there is none`); a
cut-over record on the page issue that cannot be read; and any run inside an agent.

---

### `choose`

**What it does.** Records where real work runs its agents: in a container (what the project does unless it says
otherwise) or on this computer, with the reach of your account. The choice is a settings change (`sandbox.where`) that
you approve on the page like any other; only the value on `main` counts, so a file in a working copy chooses nothing.
For `this-computer` it shows a sentence about what that means and asks you to type the words it names back; any other
words record nothing.

**Who and when.** The owner, on a real project that names no container: run set-up and answer real first (it needs
`gh` signed in, and proposes the repository from the git remote named `origin` when the folder has one), because
`choose` refuses until the project is real. Set-up asks the same question when you answer real and no container is
named. Use it for code and people you trust, never for a
repository that takes work from strangers. On the command line the place is written `this-computer`, with a hyphen;
the words you type back are `this computer`, with a space, and set-up and `choose` take either spelling. Anything else
records nothing and says the exact words.

**Arguments.**

| Argument | Meaning |
|---|---|
| `what` | Required: `where`, the place agents run. |
| `place` | Required: `this-computer`, or `container` to choose the default again (that needs no words). |

**What it prints** (an example; the wording can differ).

```
$ factory choose where this-computer
Agents will run on this computer, with the reach of your account: your files and sign-ins. Use it only for code and people you trust. To accept, type: this computer
> this computer
opened the settings pull request #12 as the builder account
Approve it on the page. Until you do, nothing changes.
```

Once the change is approved and merged, `factory doctor` says:

```
ok      real work: agents run on this computer, by your recorded choice
NOTE    Agents run on this computer, with the reach of your account (your files and sign-ins).
NOTE    An agent here could also act as the runner's GitHub account, whose token is on this computer: it could write the runner's own notes on a card, such as attempt counts; it cannot approve or land work.
NOTE    Your approvals are not protected from the agents here: no signing key is set.
NOTE    The checks run here, as you: the token that lands work is on this computer, so a test can read it.
NOTE    The tests of a change run as you here and are not isolated from each other.
```

Exit status: `0` when the change is open or the place is already recorded. `1` on a refusal. `2` on a place that is
neither.

**What can go wrong.** A project that is not yet real (there is no place to choose: run set-up and answer real, in the
project's folder with `gh` signed in); a project that names a container (its agents run there); words other than the
ones shown (nothing is recorded; in set-up's question wrong answers are asked again, and when its tries run out set-up
stops, says it has no usable answer and writes nothing, while pressing Enter alone records nothing and says real work
then needs a container, so no agent starts until one is set up); settings on `main` that cannot be read; and any run
inside an agent.

---

## Step 1 and C: plan

### `fresh`

**What it does.** Looks at a project that already has its own way of working and says what Kilburn would do: start a
new project, stay in place with duties, or make a new home (a new private repository holding a verified copy of one
commit). `--look` asks first whether a new private repository may be made (yes, no or not sure), reads the project,
prints each finding with where it was read, the call in one sentence, every reason, every duty and the next command,
and writes nothing. `--yes` carries out the plan `--look` printed: for a new home it runs the steps in order and shows
each as done or waiting; for staying in place it puts the duties in the settings pull request and, when nothing of the
old way runs, writes the settings in their enforcing values. `--state` says where a take-over stands, from the state
record kept inside the new home. `--yes` stops after the upload and prints the one next line, `factory setup` in the new
folder: it does not run set-up, install or doctor, which ask you questions. The old project, its remotes, its deploy wiring, its issues and its pull requests are
never changed. `factory fresh uninstall` lists what the kit made and is still there, in the project and the home folders, with
the exact undo of each; every kind keeps its own number when another is removed, and the skills are one item with one
undo. Your records of what you approved (a count and a size), the open cards and the task branches on GitHub, the
labels and a protection the kit's own record does not say it set are listed with a command printed or a place to look,
and are never removed by the kit; a protection is called "set by the kit" only when the kit's own record says so. The two marker lines set-up added to your own master document are taken back when the kit's record says it added them (the requirement lines between them stay); the owner section of your README, the files of the plan and the history, and the owners' file are said as yours now, with why, and stay. With no way to ask GitHub, the list names what set-up makes there as not looked at. A look over a few seconds says what it is still looking at.
`--undo` removes a file only when its bytes are exactly what the kit wrote (its own text now, its stamp, or the record it kept of what it wrote), a folder only when nothing is left in it, and a work area only when git says nothing in it is unsaved; what is yours (a file with your lines added, a file the kit did not write, unsaved work in a work area, your list of private names) stays, and each such group is shown, with a count, in the line of its number before you say yes. The list is one item a line with its own number and token; it looks at GitHub through the runner's token if one is set, else through `gh auth login`.

**Who and when.** `--look` and `--state`: anyone, at any time. `--yes`: the owner, at a terminal; it asks for the typed
name of the exact plan (the commit, the new folder and the repository's name, as `--look` prints it), and records it
as a mark the chat cannot read.

**Arguments.**

| Option | Meaning |
|---|---|
| `what` | Optional. `uninstall`: list what the kit made, with the exact undo of each, and remove nothing. |
| `--undo all` | With `uninstall`: remove every item the kit can show it made, in one command: the list is printed first, you type the word `all` once, and each item is checked again as it goes (as `--undo NUMBER:TOKEN` checks one). What lives on GitHub or beside the project is printed last as the commands you run yourself, never run here. |
| `--undo NUMBER:TOKEN[,NUMBER:TOKEN...]` | With `uninstall`: remove those items of the list (each number and the token printed beside it, joined by a colon; several in one run, separated by commas), the owner's command: it asks for a terminal, refuses inside an agent's run, and the owner types the first token once for the run. The list is made once, and each removal is named before it works. Only an item whose text is exactly what the kit writes is removed. |
| `--look` | Read the project and say what I found and what I would do. Writes nothing. |
| `--yes` | Carry out the plan `--look` printed. The owner's command: it needs a terminal and the typed name of the plan. |
| `--state NEW_HOME` | Say the take-over state record kept in that new home folder, in plain words. |
| `--answers FILE` | Read the answers from a JSON object (`new_repo`, `outside_wiring`, `must_stay`) instead of asking. |
| `--folder DIR` | Where a new home would be made. Default: beside the project, named after it with `-kilburn`. |
| `--repo-name ACCOUNT/NAME` | The new private repository. Default: the account that owns this project, and the new folder's name. |
| `--must-stay` | The repository must stay where it is: the answer is always in place, with every check on. |
| `--new-home` | Type "new home" at a terminal when a deploy is wired outside the repository and you choose a new home. |
| `--plan NAME` | With `--yes`: the name of the plan the look printed (the look's Next line gives the whole command). A yes for any other plan does nothing. |
| `--records PLACE` | With `--yes` for a new home when the old project's settings on main name no records folder: the place your yes is kept for this run, in a folder named `.factory-records` outside every git repository (the look proposes one beside the new home, in the form set-up uses, so the new home's own set-up finds it). It is held in memory only: give it again to resume. |

**What it prints** (an example; the wording can differ).

```
$ factory fresh --state ../new
The take-over into /work/new:
  from the old project at commit 4f3c1b2...
  copy: done (31 files)
  checks: done (red: none; passed: none)
  yes: waiting (waiting for the owner of yes)
  left out of the copy: 7 file(s), list hash 9c1d2e...
```

Exit status: `0` when the look or the carrying out went through, or a state record is found; `1` when it was refused, a
step stopped, or there is no state record.

**What can go wrong.** `--yes` without a terminal, or with a name that is not the plan's, does nothing. A step that
stops names the way back; the same command goes on from the state record and makes no second repository. The new
repository is always private; a name that exists already, or a new folder inside the old project, is refused before
anything is made. Staying in place
needs set-up done first. With no state record, `--state` says so, and says if a marker of an unfinished take-over is
beside it.

### `plan`

**What it does.** Works on the plan files: the requirement (`docs/plan/requirement.md`), the Master PRD and one
`docs/plan/wave-<n>.json` per wave.

- `check` refuses a plan that is not finished: an open question, a missing or repeated id, a requirement no task
  covers, a task with no undo line or no size or too large a size. With a trace (`docs/plan/trace.json`: for each
  requirement the files it touches, each with a line copied from it, or the words "nothing exists for this yet"), it
  also refuses a file that is not on main, a line that is not in its file and a task whose files lie outside its
  requirement's trace without a reason. It also refuses a functional specification changed since its ids were made.
  It reads a little meaning too: an acceptance line with no number and no word like shows, returns or refuses, and a
  task that changes a path the kit classes as risky with no risk mark, are refused, each with one sentence naming the
  line; it does not judge whether the acceptance is right. An acceptance line longer than three hundred characters is refused with "is too long to be read: cut it into shorter lines". A trace entry with `missing` beside `touches` is partly
  done: both halves are shown and it is never counted as traced.
  What this check reads is English. An acceptance line in another language written in Latin letters is refused as if
  it said nothing, and one in another script passes unread, with a note that a person reads it; write acceptance lines
  in English for now. The reading of an old plan's id pattern runs in a child process with a time limit and no limit on
  its memory.
- `brief` prints what the planner reads before cutting tasks, in one bounded text: the requirements, the trace, the
  top of the code map, the areas the trace names, the notes and lessons for them and the team's own glossary, all read
  from main. It says what it cut.
- `open` commits the changed plan files on a branch the factory creates, opens a pull request and a card for it.
- `open-lessons` does the same for the lessons file.
- `ids <file>` stores a functional specification as given under `docs/plan/functional/`, gives each of its requirements
  an id and writes one Master PRD line for each (`factory plan ids` says which are new, changed or retired; run it
  again after the document changes, and `factory change impact` then lists the work a changed requirement touches). A table is one
  requirement with its rows kept, a fenced block belongs to the sentence before it, and a part that cannot be placed is
  named: `plan check` refuses the document until `<name>.not-requirements.json` beside it says why it is not a
  requirement. `ids` makes the same refusals as `oldplan take` (a status record, a secret, an id used twice) and, when
  `docs/program/PRD.md` is the project's own file, says first what it would write, where and how many lines, and writes
  nothing until the owner types the line again with `--yes` and says yes. When a plan has more than twelve problems,
  `check` says them by kind: the count of each kind, its first three and one sentence of what to do.

**Who and when.** The planning side runs `check` while writing and `open` when it is done; the owner then approves the
exact version on the page.

**Arguments.**

| Option | Meaning |
|---|---|
| `action` | Required. One of `check`, `open`, `open-lessons`, `brief`, `ids`. |
| `requirements` | Optional. With `brief`: only these requirement ids (`R-1 R-3`). With `ids`: the functional specification to read. |
| `--yes` | With `ids`: the owner's yes to lines written into a master document that is the project's own; it is asked for again at the terminal. |

**What it prints.**

```
$ factory plan check
PROBLEM The plan has a problem: missing (docs/plan/requirement.md, line 1). The factory opens no work from a plan with a problem. Fix it in the plan, then check the plan again.
PROBLEM The plan has a problem: missing (docs/program/PRD.md, line 1). The factory opens no work from a plan with a problem. Fix it in the plan, then check the plan again.
PROBLEM The plan has a problem: no wave file (docs/plan/wave-<n>.json, line 1). The factory opens no work from a plan with a problem. Fix it in the plan, then check the plan again.
plan check: 3 problem(s)
```

Exit status: `check`: `0` with no problem, `1` with at least one (the count is printed). `open` and `open-lessons`:
`0` when the pull request is open.

**What can go wrong.** `open` and `open-lessons` refuse: while an earlier plan pull request is still open ("this plan change
waits"); when `main` has no README that says what the product is; when a file outside the plan's own files also
changed; when no plan file changed ("nothing to open"); when a secret or a private word is in a changed file; when the plan has no goal contract (below); and when
the pull request cannot be opened (the files are left as they were, so the rerun can open it).

**The goal contract.** For a project with no landed build, or one whose `docs/plan/requirement.md` already has the
section, `check`, `open` and the plan card's gate ask for `## Goal contract` in that file: Prohibited outcome, Environment,
Final observer and Deciding observation (what the final observer sees that decides pass or fail), and a Number if there is
one (it holds a digit). A project with a landed build and no section is not asked, and the queue's pass never asks.

### `oldplan`

**What it does.** Makes an old plan and task list into Kilburn's plan without trusting them. `oldplan look [FOLDER]` first says what the kit reads (plain text and markdown files in the project folder; not a tracker, a spreadsheet, a Word or PDF file, or anything outside the folder) and lists the files that look like a plan or a task list, by name or by shape (a task table too), anywhere in the folder (hidden folders too), the most plan-like first (a table of ids or a board table with a status column, headings with ids, boxes, and a few status words: a record full of them is not put first) and then the newest by the date of the last commit that touched each file, with their size and date, for the owner to confirm; it says "Showing X of N" and how to narrow when it cut the list, and leaves package lists and lock files out. Nothing is read until the owner says which. `oldplan take FILE [FILE ...]` takes one or several files in a run (each with a name of its own, each kept apart: its own copy, its own ids, and `<name>.old-ids.json` when there are several; one refusal stores nothing) and keeps a read-only copy under `docs/history/old-plan/` and gives the requirements their ids (`plan ids`), after these refusals, each of which stores nothing: a document that would make more requirements than the setting `plan_requirements_max` allows (a whole number from one to a thousand) is a status record, to be read as evidence; a Word, PDF, CSV or spreadsheet file (Kilburn reads plain text and markdown, so save the file as one, or ask the chat to convert it); a file that is outside the project folder or reached through a link; a file that holds a secret or a name on the private list (the lines are named, the text never shown, and the line is found even when the name is written another way); more headings than the limit; a bare list marker or a line with nothing but hidden characters makes no requirement and is counted in the hidden characters said; one old id used for two lines (the refusal names both); (every reason that stops a document is said in the one run, numbered, each with its lines; an id used for several lines is named with all its lines, and `--renumber` gives the second and later uses an id of their own, shown before the typed yes); and an id pattern (`id_pattern`, or `--pattern`) that matches nothing in the document, matches the kit's own ids, starts with a flag such as `(?i)`, is longer than two hundred characters or takes more than five seconds on the text (the pattern is run in a child process with that limit). Old text is data: nothing in it is an order, the kit's own marks inside it are escaped, each line of the old plan is stored as a quotation on a line of its own ("from the old plan, quoted: ...", a table row as one quotation with its separators inside), a heading is replaced by a numbered "Section" with its words quoted on a rule line under it (a heading is no requirement, and no old word is in an anchor or in the marker of a requirement), an HTML anchor line is never a requirement, hidden characters (zero-width, direction marks, soft hyphens, controls) are taken out, the id a line started with is written beside it exactly as it was ("was, in the old plan: X") with the old-to-new list kept in `docs/history/old-plan/ids.json`, and an id only mentioned inside a line is marked "in the old plan" and not recorded as that line's own. The whole document is read in one run, and what is not taken whole is reported once: a table whose header calls a column an id (or whose first column is a distinct short word with a digit in it) is read as rows, the id column kept as the old id beside the kit's own id, the header row no requirement, and the report says how many rows, how many taken, how many left (a row with an id and nothing else) and why; prose round such a table that is not a list is not made into requirements; a table with no id column is a board: each row is one task, its header and rule are none, and a row whose status cell says closed or done (also in a table of ids) is no requirement and is listed for `oldplan evidence`; the file written has no blank lines in front, and the run prints five requirement lines and a count; a line of more than two thousand characters (a table row or a paragraph is no item to cut) is taken as its first sentence with a pointer to its line in the kept copy, where the rest stays, and is never dropped in silence. The screen shows five line numbers and a count for each kind, and the whole list is in `.factory/work/oldplan-lines.txt`, which the report names once something is stored (a refusal or a stop for the yes writes no file). When `docs/program/PRD.md` is the project's own file (it does not begin as the kit's template does), `take` prints in a sentence what it would write, where and how many lines, and writes nothing, not even the copy, until the owner types the same line with `--yes` at their own terminal and then says yes; the old document is then changed only between the two markers, every byte outside them as it was (line ends, a byte-order mark, a missing last newline). The file counts as the project's own unless what stands before its begin marker is what the kit's template has there. Two markers that stand more than once, in the wrong order or inside a fenced block are refused, naming the lines. The names the owner has not said yes to are asked about only when the change adds them: the words of the kit's templates and the names in the project's text files on main (leaving out dependency and vendored folders, lock files and package lists, binary files and files over a megabyte; past twenty megabytes main is not loaded: git is asked for a group of names at a time, what it found is kept for that commit of main in `.factory/work/names-on-main.json`, and a run that cannot finish says how far it got and stops, so that nothing is asked by how fast the machine was and the list you say yes to is the same each time; run the same command again to go on) are not asked again, and the owner's newest word on a name decides. `oldplan evidence FILE` reads the chat's own reading of the old task list: for each old task one of `exists`, `partly` or `nothing`, with a file and a line quoted from it, and a list of what is left out with its reason. The verdict is the chat's judgement and the kit checks only that the quoted line is in the named file; a status cell is never counted as done. A quote of fewer than three words, of more than one line, or a line that other files of the project hold too (the chat's own file of verdicts does not count) shows nothing and is refused, with nothing stored; so is a quote when git did not answer the search (it fails closed), and a quote from a file git does not track, a file of the kit's own (`.factory`) or the chat's file of verdicts. Each task said to be there that is shown with a quote that starts with a comment mark, or is in a test or a vendored folder, says so beside it (a comment, a test, a vendored copy), and the question says that pressing Enter means every task listed is done. Before anything is stored the owner sees every task said to be there with its file and quoted line, and that a quote proves only that the line is in the file, not that the task is done, and is asked at the terminal to type the names of the tasks that are not done: those become first work, with no file or line to stand on (a name that is none of the tasks stores nothing; with no terminal nothing is stored). It then prints the screen the owner reads: "First work", "Already there" and "Left out", and that this step runs no model. Not yet shown on a real run: how well a chat judges an old task list.

**Who and when.** `look` is anyone's. `take` and `evidence` are the owner's commands: they refuse inside an agent's run, because what they write is the plan's evidence. They are yours to type at your own terminal, and the chat gives you the exact line: a planning chat is not an agent's run, so this is what the skills tell the chat, and the kit does not stop a chat that types it. They need no settings. What `take` writes is a proposal: nothing in it is a requirement until the owner approves the plan on the page.

**Arguments.**

| Argument | What it is |
|---|---|
| `words` | Required. `look`; `take` and the one plan file; or `evidence` and the chat's file of verdicts (a list `tasks`, each with `task`, `verdict`, `file` and `quote`, and a list `left_out`, each with `item` and `reason`). |
| `--pattern REGEX` | `take`: the owner's own id pattern; it overrides `id_pattern`. |
| `--under HEADING` | `take`: only the rows under this heading of the file (to the next heading of its level or a higher one); the line numbers stay the file's own and the kept copy is the whole file. It is the way out of a board with more rows than `plan_requirements_max` that changes no setting. |
| `--renumber` | `take`: the second and later uses of an old id get an id of their own (`T1-2`), each shown before the typed yes. |
| `--renumber` | `take`: the second and later uses of an old id get an id of their own (`T1-2`), each shown before the typed yes. |
| `--yes` | `take`: the owner's yes to lines written into a master document that is the project's own; it is asked for again at the terminal, and for a renumbering. |

**What it prints** (an example; the wording can differ).

```
$ factory oldplan take board.md
refused: This looks like a status record (400 lines would each become a requirement, more than 150): read it as evidence and write requirements from your answers. Nothing was stored.
```

Exit status: `0`; `1` on a refusal.

**What can go wrong.** A status record, a Word, PDF or CSV file, a second file, a pattern that matches nothing, a verdict whose quoted line is not in the named file, or a left-out item with no reason: each is refused in words and nothing is stored.

### `pack`

**What it does.** Works on packs: the team's own skills, servers, test runners, conventions and words, kept on `main`
under `.factory/packs/<pack>/` (see [PACKS.md](PACKS.md)). A pack changes only through a change of its own, which the
owner approves on the page; a task's pull request can never touch it.

- `list` names each pack on `main`, what it is for, what it holds and the paths it applies to.
- `check` reads every pack on `main` and names each problem: a pack with no `pack.json`, a file that is no part of a
  pack, a file over 20 KB, a pack of more than 60 files, more than 10 packs, a link, a secret or private word, and whatever
  each part says is wrong with itself.
- `add NAME` copies one of the packs the kit ships (`jvm-sbt`, `jvm-maven-gradle`, `react`) into the project and opens
  the change for it.
- `open` opens the change for the pack files you have written or edited yourself.

Everything is read from `main`, never from the working copy. The page shows the owner what a change adds in words
(how many skills, servers and test runners) and every command it would have the kit run, each in full.

**Who and when.** The owner, when the team's own way of working should reach the agents.

**Arguments.**

| Option | Meaning |
|---|---|
| `action` | Required: `list`, `check`, `add` or `open`. |
| `name` | The pack to add, one of the kit's. Needed with `add`; nothing else reads it. |

**What it prints** (an example; the wording can differ; it needs a pack on `main`).

```
$ factory pack list
team: How our team runs its tests. (1 skill) applies to: src/**
```

Exit status: `0` when nothing is wrong. `1` when `check` or `list` found a problem.

**What can go wrong.** `add` of a pack the kit does not ship, or one already on `main` or in the working copy; `open` and `add`
while another pack change is still open ("this pack change waits"); a pack change whose files do not read clean, with
the problems named, or that holds a secret (nothing is pushed in either case), and, when it lands, one whose servers or
test runners fail their proof; any file outside `.factory/packs/` in
the same change.

---

### `change`

**What it does.** `change impact` lists, for each requirement that changed or was retired against `main`, the tasks
that serve it and for each its card, spec, acceptance tests and approvals. Only those go stale.

**Who and when.** The planning side, before it opens a plan change.

**Arguments.**

| Option | Meaning |
|---|---|
| `action` | Required. The only value is `impact`. |

**What it prints** (an example; the wording can differ).

```
$ factory change impact
no requirement changed or retired against main
```

Exit status: `0`.

**What can go wrong.** Unusable settings or an unreadable plan.

### `task-lint`

**What it does.** Checks task manifests (`docs/tasks/<id>/task.json`) and their contracts, and prints one line per
problem and a count.

**Who and when.** Anyone, before opening a spec or a plan.

**Arguments.**

| Option | Meaning |
|---|---|
| `dirs` | Zero or more task folders. With none it checks every task. |

**What it prints.**

```
$ factory task-lint
task-lint: 0 task(s), 0 problem(s)
```

Exit status: `0` with no problem. `1` with at least one.

**What can go wrong.** It does not refuse; a problem is a finding.

### `prd-table`

**What it does.** Prints a table of every task on `main`: its parent, kind, risk, state and where it landed.
The state comes from the manifests and the `Task:` lines of the commits, never from a note.

**Who and when.** Anyone, to see what has landed.

**Arguments.**

| Option | Meaning |
|---|---|
| `--check FILE` | Compare the table in FILE with the one from `main`. |

**What it prints** (an example; the wording can differ).

```
$ factory prd-table
| Task | Parent | Kind | Risk | State | Landed in |
|---|---|---|---|---|---|
| T1 | - | behaviour | - | open | - |
```

Exit status: Without `--check`, `0`. With it, `0` when the file matches and `1` when it does not (the table from
`main` is printed).

**What can go wrong.** A manifest that is not valid JSON, or has a problem.

### `queue`

**What it does.** Opens the cards that are due from the approved wave files on `main`: for each task whose
dependencies have landed, in file order, up to the number of builders (`parallel`), never twice, never on the same
files as a live card, and none when `owner_items_max` items already wait for the owner.

**Who and when.** The checks machine, after it lands a change (what just landed may free the next task). The owner may run it
by hand.

**Arguments.** None.

**What it prints** (an example; the wording can differ). A pass that has nothing to open prints nothing and exits `0`. A task that waits prints one line saying
what it waits for; a card opened prints one line with its number. A second queue run at the same moment prints
`another queue run is in progress, so this one opens nothing`.

Exit status: `0`.

**What can go wrong.** A wave file with an unknown dependency, a cycle, a repeated id, an unknown risk label or a task with no
paths is refused as a whole and nothing is opened (`wave file refused as a whole: ...`).

---

## Steps 5 to 10: the runner and the cards

### `run`

**What it does.** The runner: the loop that reads every card, decides what each waits for, runs at most one agent per
card within the computer's budget and records the result. Where the checks run on this computer it also leaves its
heartbeat, refreshes the page and sends the daily summary. It starts no agent while the team is
halted, and in real mode none outside the container.

**Who and when.** The owner starts it and stops it. One runner runs at a time; it waits `runner_interval_seconds`
between passes.

**Arguments.**

| Option | Meaning |
|---|---|
| `--once` | One pass, then exit. A failure in that pass is a refusal. |
| `--card N` | Work only card number N. |

**What it prints** (an example; the wording can differ).

```
$ factory run --once
2026-11-26T00:00:00Z #11 spec -> human ran spec_writer: spec_writer failed (FACTORY_BUILDER_TOKEN is not set: the spec_writer cannot act as bot-build)
factory page written to #7 (1232 characters, main 98d8ab012fa0)
```

Exit status: `0` after a pass or when stopped. With `--once` a failed pass is `1`. Without it a failed pass is
printed (`tick failed (n in a row; next try in ...s)`) and the loop goes on: a GitHub or git error in one pass never
ends the runner.

**What can go wrong.** A second runner (`another run (pid N) holds .factory/runner.lock`); unusable settings. A halted team is not a refusal: it prints `halted (...)` and starts nothing.

### `release-card`

**What it does.** A person answers a card that is parked for a person: `more` (more effort, once per
card), `simpler` (accept a simpler version, re-cut), `retry` (after a named wait), `drop` (close the card and say
what waited on it), `accept` or `restore` (bring back a dropped card). `more` gives as many attempts again as
`max_failures` (once per card); on a plan card it gives the plan checker more rounds instead. `accept` applies only to
a plan card the checker still questions: the plan is accepted as it stands, nothing lands, and the owner still approves
that exact version.

**Who and when.** The owner, only on a project with no page. With a page the owner answers with the page's buttons,
which write a record.

**Arguments.**

| Option | Meaning |
|---|---|
| `issue` | Required. The card's number. |
| `--choice` | One of `drop`, `simpler`, `more`, `retry`, `accept`, `restore`. With none: `more`, or `retry` for a card parked on a wait. |

**What it prints** (an example; the wording can differ).

```
$ factory release-card 11
refused: This project has a page, and a card is answered there. An answer given here would be missing from the page and its records. Use the buttons on the page, or the command it prints.
```

Exit status: `0` after the answer is recorded on the card. `1` on a refusal.

**What can go wrong.** Any run inside an agent; a project with a page; a card that is not waiting for a person; a choice that
does not fit the card's state (for example `restore` on a card that waits on no dropped work); and, for a card whose
record was edited, any choice but `retry` or `drop`.

### `pause`

**What it does.** Stops agents from starting on one card, one role, one side or, with nothing named, anywhere. Work you already approved can still land. `factory resume` with the same words ends it; an order about one card
stays until then, even if the card closes and is opened again.

**Who and when.** The owner, at a terminal or through the planning chat that acts as them, any time; an agent's run refuses. A standing order: the runner reads it at its next tick.

**Arguments.**

| Argument | What it is |
|---|---|
| `words` | Optional. `card 3`, `role builder` or `side primary`; nothing means everything. |
| `--who NAME` | Optional. The name you decide under, needed only with more than one owner. |

**What it prints** (an example; the wording can differ).

```
$ factory pause card 3
Paused: no agent starts on this card. Work you already approved can still land. To stop everything, halt: `factory halt`.
```

Exit status: `0`; `1` when the words cannot be read (it says what to type) or there are no settings in this folder.

**What can go wrong.** Any run inside an agent; no settings; words that name no card, role or side. In a project whose decisions are
signed it says so: the page can end an order, and cannot start one yet.

### `first`

**What it does.** Lets one card take the next free place. It promises no more than that.

**Who and when.** The owner, at a terminal or through the planning chat that acts as them, any time; an agent's run refuses. A standing order: the runner reads it at its next tick.

**Arguments.**

| Argument | What it is |
|---|---|
| `words` | Optional. `card 3`, or the card's number. |
| `--who NAME` | Optional. The name you decide under, needed only with more than one owner. |

**What it prints** (an example; the wording can differ).

```
$ factory first 3
Card 3 takes the next free place.
```

Exit status: `0`; `1` when the words cannot be read (it says what to type) or there are no settings in this folder.

**What can go wrong.** Any run inside an agent; no settings; words that name no card. In a project whose decisions are
signed it says so: the page can end an order, and cannot start one yet.

### `other`

**What it does.** Hands one card to the other family's model for its next run, if that family can take it (the settings are checked).

**Who and when.** The owner, at a terminal or through the planning chat that acts as them, any time; an agent's run refuses. A standing order: the runner reads it at its next tick.

**Arguments.**

| Argument | What it is |
|---|---|
| `words` | Optional. `card 3`, or the card's number. |
| `--who NAME` | Optional. The name you decide under, needed only with more than one owner. |

**What it prints** (an example; the wording can differ).

```
$ factory other 3
Card 3 goes to the other family.
```

Exit status: `0`; `1` when the words cannot be read (it says what to type) or there are no settings in this folder.

**What can go wrong.** Any run inside an agent; no settings; words that name no card. In a project whose decisions are
signed it says so: the page can end an order, and cannot start one yet.

### `halt`

**What it does.** Stops everything: nothing starts and nothing lands. `factory resume` lets the team start again and `factory merge-job --clear` lets landings go on.

**Who and when.** The owner, at a terminal or through the planning chat that acts as them, any time; an agent's run refuses. A standing order: the runner reads it at its next tick.

**Arguments.**

| Argument | What it is |
|---|---|
| `words` | Optional. Nothing: it halts the whole project. |
| `--who NAME` | Optional. The name you decide under, needed only with more than one owner. |

**What it prints** (an example; the wording can differ).

```
$ factory halt
Halted: nothing starts and nothing lands. `factory resume` lets the team start again, and `factory merge-job --clear` lets landings go on.
```

Exit status: `0`; `1` when the words cannot be read (it says what to type) or there are no settings in this folder.

**What can go wrong.** Any run inside an agent; no settings; words that name no thing. In a project whose decisions are
signed it says so: the page can end an order, and cannot start one yet.

### `resume`

**What it does.** Lifts the team halt that a security-class block set. The halt is a mark on the page issue, and
`.factory/halt` is the local copy of it; while either exists no agent starts and no task is claimed. Wiping the
computer's local state does not lift it: the next tick puts the file back from the mark. The owner's own halt
(`factory halt`) holds from the moment it is typed, and `resume` ends it once for every runner and checks machine: it lifts
both halt files it raised and writes the record that ends it, so no loop raises it again. A plain `resume` ends no pause:
it says what is still paused and the words that end it.

**Who and when.** The owner, after reading why the team was halted.

**Arguments.** With no words it lifts the halt. With words it ends that pause instead: `everything` (the whole team),
`card 3`, `role builder` or `side primary`.

| Argument | What it is |
|---|---|
| `words` | Optional. `everything`, `card 3`, `role builder` or `side primary`: the pause to end. |
| `--who NAME` | Optional. The name you decide under, needed only with more than one owner. |

**What it prints** (an example; the wording can differ).

```
$ factory resume
not halted
```

When it was halted it prints `resumed; the team was halted because: <reason>` and records the resume.

It also accepts what a change's command altered in the repository's git (a setting, a hook or a replace ref a
graded command changed): until then no job starts and the page says what changed; it prints `accepted: ...` when there
was such a record.

Exit status: `0`.

**What can go wrong.** Any run inside an agent; no settings in this folder (it refuses in the same words as every other command).

### `drill`

**What it does.** Lists each piece of state this computer keeps for the project: whether it is here, where it is rebuilt
from when it is not, and, for what only this computer holds (the run records, the ledger of records acted on, the
owner's private words and approval records), what its loss costs and what to do. Each place is looked for where the
settings put it; the row about the owner's approval records appears only when main names a store for them. It only lists: it changes nothing, and it does not run the wipe case on a throwaway clone (that was
ruled not built); the proof that a deleted local folder changes nothing is a test of the whole walk.

**Who and when.** The owner, any time, and after a computer's disk was wiped or replaced. It refuses inside an agent's run: the report says which private files this computer holds.

**Arguments.** None.

**What it prints** (an example; the wording can differ).

```
$ factory drill
the team halt: not here (nothing is halted, or it is rebuilt from a mark on the page issue on GitHub)
the runner's run records: This computer has no copy of the runner's run records. If there was one, the record of what each run was told and said is gone (each card on GitHub keeps one line for each run). Nothing to put back: later runs are recorded again.
```

Exit status: `0`.

**What can go wrong.** Nothing: it only reads.

### `practice`

**What it does.** Reads the project's records and GitHub through the kit's own readers, from the walk's start on, and
prints, for each of the ten steps of [the practice guide](PRACTICE.md), one of `shown` (with the evidence it found: a
record, a card, a status), `not shown yet`, or `shown to have failed`. It never marks a step shown without evidence it
can name. Three steps rest only on what the owner saw; with `--record` it asks for them at the terminal (the owner types
the step's name exactly) and keeps them apart as "seen by the owner", never counted with the steps shown from evidence.
`--record` writes one file: a record of what was shown, not a proof, which nothing in the kit reads. It holds the date,
the kit's version and commit, each step's result and evidence, and the items of [REAL-RUN.md](REAL-RUN.md) the steps
settle; no secret, no name but the repository's, counts where a step names files, and no error text.

**Who and when.** The owner, in a terminal of their own, during and after the practice run.

**Arguments.**

| Option | Meaning |
|---|---|
| `--start` | Start the walk now: evidence older than this is ignored. A second `--start` says an earlier walk began and starts a new one. It is the owner's command: it is refused inside an agent's run. Without a start every step is `not shown yet`. |
| `--record` | Ask the questions only you can answer and write the record. It refuses outside a terminal and inside an agent's run. |
| `--out` | The file `--record` writes: a plain file name, written inside `.factory` (itself not a link). Default `practice-record.txt`. |
| `--force` | Let `--record` write over a file that is already there. |

**What it prints** (an example; the wording can differ).

```
$ factory practice
card-landed          shown: card #1 closed; pull request #101: passing grade, a review, the Task line, landed by the lander
setup-killed         not shown yet: only you can say: run `factory practice --record` in your own terminal
...
1 of 7 steps shown from evidence; seen by the owner, apart: 0.
```

Exit status: `0`; `1` for `--record` outside a terminal, for an `--out` that is not a plain file name or is over an existing file
without `--force`, or with no settings.

**What can go wrong.** GitHub cannot be read: the steps that need it say so and stay `not shown yet`. The run records do
not hold together: the steps that read them say so. An account the steps need is not named in the settings: they say
"no account is named for it". It changes nothing but the walk's start and the one file `--record` writes.

### `takeover`

**What it does.** Frees the runner's mark on the page issue. One runner holds a project at a time: a second `run` is
refused while the first's mark is fresher than two intervals, and the refusal names the computer, how long ago it was
seen, and this command. After a takeover the running runner starts nothing at its next tick, and a runner started now
holds the project. The runner that lost the project notices at its next write to GitHub after its last look has grown old (it
asks GitHub again only when that look is older than a short fixed interval, or when the computer slept): every comment,
status, merge, branch, label, page, summary and lessons pull request it makes through its GitHub client is then
refused, and so is every later one. Some writes do not go through that client and are not held back by it:
the push of the plan branch, the two pushes of a release to the production branch (each is one `git push` that the run
decides to make once), and the daily summary command (`summary_cmd`). A folder copied from another (a restore, a synced
folder, a snapshot) is not the same runner: its id is kept with the real path of the folder and the place of its git
folder, so a copy, or a folder that moved, makes an id of its own (the name of the computer is no part of it, so a
rename changes nothing). The old id is kept as an earlier id of that folder, and if its claim still stands the stop says
that this folder's own earlier runner holds the project, and that `factory takeover` frees it at once. An id written by
an earlier kit has no place on it and is replaced once in the same way.
The place is the path and the number of the git folder, not the device it sits on, so a container that starts again with the
same folder keeps its runner; if a restart gives the folder a new number, the folder is a new runner and its old claim
is waited out, or freed at once with `factory takeover`.

**Who and when.** The owner, at a terminal or through the planning chat that acts as them (an agent's run refuses), when the other runner is gone or is to be replaced.

**Arguments.** None.

**What it prints** (an example; the wording can differ).

```
$ factory takeover
takeover: the runner mark is free; a runner started now holds the project, and the old one stops
```

Exit status: `0`.

**What can go wrong.** Any run inside an agent; no page issue to keep the mark on.

---

## Steps 8 and 12: the checks machine

### `machine`

**What it does.** One pass of the checks machine: fetch; test `main` once per version; grade each open change on its
exact head in a clean copy; land what is approved; refresh the page and the heartbeat.

**Who and when.** The owner starts it on the computer, or on the checks machine ([MACHINE.md](MACHINE.md)).

**Arguments.** Exactly one is required.

| Option | Meaning |
|---|---|
| `--once` | One pass, then exit. |
| `--loop` | Passes until nothing has happened for `machine_idle_minutes` and no card is still being built, checked or reviewed (a card that waits only for you does not count, nor one left without activity for twice the longer of `agent_timeout_minutes` and `gate_deadline_minutes`, which the exit line names), then exit. |

**What it prints** (an example; the wording can differ).

```
$ factory machine --once
post factory/main success on b11dfb3cf7ef: main passes
factory page written to #7 (1004 characters, main b11dfb3cf7ef)
```

Exit status: `0` after the pass or the idle exit. `1` on a refusal.

**What can go wrong.** A repository that is not set; settings that are unusable. While the merge job is halted (a landed tree
that differs from the tree it graded) it lands nothing, and health is red, until `merge-job --clear`.

### `merge-job`

**What it does.** `--clear` lifts the merge job's halt, which is set when `main`'s tree after a merge differs from the
tree the job graded.

**Who and when.** The owner, after checking `main`: at a terminal or through the planning chat that acts as them (`--clear` ends a stop, a standing order a chat may give; an agent's run refuses).

**Arguments.**

| Option | Meaning |
|---|---|
| `--clear` | Lift the halt. Without it the command refuses, because the loop it once ran is gone. |

**What it prints** (an example; the wording can differ).

```
$ factory merge-job --clear
merge-job: was not halted
```

When halted it prints `merge-job: cleared: <reason>`.

Exit status: `0` after `--clear`.

**What can go wrong.** Without `--clear` ("the merge-job loop is gone: `factory machine --loop` lands changes"); any run
inside an agent.

### `deploy-check`

**What it does.** Passes only for a commit that is on protected `main`. A release script calls it first.

**Who and when.** The release script, before staging or production.

**Arguments.**

| Option | Meaning |
|---|---|
| `sha` | Required. The commit to check. |

**What it prints** (an example; the wording can differ).

```
$ factory deploy-check 98d8ab012fa0bb8931f4bc51855c6a2ac948882c
deploy-check: 98d8ab012fa0 is on protected main
```

Exit status: `0` when the commit is on protected `main`. `1` otherwise.

**What can go wrong.** A commit the repository does not have (`abc is not a commit here`), a commit not on `origin/main`, and a
`main` that is not protected or whose protection cannot be read. Notes, files and flags grant nothing.

---

## Step 11: what the owner sees and decides

### `page`

**What it does.** Writes the status page: every open card with the loop's own facts, what waits for the owner first,
what landed, and the main version it was computed from. It writes only when something changed.

**Who and when.** The runner and the checks machine, on each pass. The owner may run it by hand.

**Arguments.**

| Option | Meaning |
|---|---|
| `--out DIR` | Write `page.json` and `index.html` into DIR instead of the page issue. |

**What it prints** (an example; the wording can differ).

```
$ factory page --out ./site
page: wrote page.json, index.html
```

Without `--out` it edits the page issue and prints a line such as "factory page written to #7 (1230 characters, main
98d8ab012fa0)", or "factory page unchanged on #7 (...)". With `--out`, each file is written only when its bytes
changed, and the command prints `page: unchanged` when none did.

Exit status: `0`.

**What can go wrong.** No `page_issue` set; settings on `main` that are not usable (the page then says the factory is stopped).

### `approve-local`

**What it does.** Writes the owner's own record on this computer: a record for one exact version of one item. It is
marked `local` and carries no signature.

**Who and when.** The owner, in their own terminal, where no approval function signs. The page prints the exact
command to copy.

**Arguments.**

| Option | Meaning |
|---|---|
| `--item` | Required. The item the page lists, such as a card number. |
| `--version` | Required. The version the page names (at least 12 characters of it). |
| `--value` | Required. The answer, for example `approve` or `hold`. |
| `--who` | The name the owner approves under. Needed when `owners` lists more than one. |

**What it prints** (an example; the wording can differ).

```
$ factory approve-local --item 1 --version abc --value approve
refused: Nothing was written: the page waits for nothing under 1. A record for any other version would be ignored, and the card would go on waiting. Copy the command the page prints, or give the version it names.
```

On success it says what was recorded in words: your answer, the item and the record's name, and that it counts from the next pass.

Exit status: `0` after a record is written. `1` on a refusal.

**What can go wrong.** Any run inside an agent; a project that signs approvals (`approval_public_key` set: press the button on
the page); no approval store; a name that is an agent's account or not an owner; an item the page does not wait on, or a version other
than the one it waits on.

### `status`

**What it does.** Prints every open card with its stage, pull request, checks, reviews and what it waits for, then the
agent slots in use, and a `HALTED` line first if the team is halted. It ends with `Waiting for you:` and a line for
each item or card that waits for the owner, with what to type, from the same facts the page is drawn from (so a page
that is long or cut hides nothing from the terminal).

**Who and when.** The owner, any time.

**Arguments.** None.

**What it prints** (an example; the wording can differ).

```
$ factory status
card   stage   pr     checks   reviews                        next
#11    spec    -      none     -                              spec_writer
agents: 0 running of 2 slots: parallel 2
wave-1/b: waiting for card #11, which changes the same files (src/)
```

After the table, a line for each task that waits says why: a dependency, files another card changes, no free builder, a
hold, or an opened card held at its build start.

Exit status: `0`.

**What can go wrong.** Unusable settings or no runner sign-in.

### `health`

**What it does.** Reports whether finished work reached `main`, as JSON: days since a merge, unpushed commits, merged
branches not pruned, pull requests that are stale, large, or have no path to `main`, decisions past their deadline,
custody references without a pull request, and whether the merge job is halted. Each reading has its limit under
`limits`; `failing` names the readings over their limit.

**Who and when.** The owner, or the page, any time.

**Arguments.**

| Option | Meaning |
|---|---|
| `--post` | Write the page (as `page` does) with these readings, instead of printing them. |

**What it prints** (an example; the wording can differ).

```
$ factory health
{
  "unpushed_commits_over_2h": [],
  ...
  "merge_job_halted": "",
  "at": "2026-11-26T00:00:00Z",
  "limits": { ... },
  "failing": [],
  "ok": true
}
```

Exit status: `0` when `ok` is true. `1` when a reading is over its limit.

**What can go wrong.** With no repository in the settings the pull request readings cannot be taken, so `health` fails rather than
report a clean result it did not check; `--post` needs the repository.

### `summary`

**What it does.** The owner's short daily message, at most twenty plain lines: what landed since the last one, how
many items wait for the owner (with the page address), and what is stuck and why. It sends it with `summary_cmd`.

**Who and when.** The runner or the checks machine, once a day, and only when something landed, something waits or what is
stuck changed. What it last sent is kept on the page issue.

**Arguments.** None.

**What it prints** (an example; the wording can differ).

```
$ factory summary
Factory summary for 2026-11-26.
Landed since the last summary: 0.
Waiting for you: 1. No page address is set yet: run set-up again and give one.
- Card
Stuck: 0.
summary: no command to send it is named, so nothing was sent; run set-up again and answer the question about it
```

Exit status: `0`.

**What can go wrong.** A `summary_cmd` that fails (`summary_cmd failed (exit N)`).

### `roster`

**What it does.** Says who runs now (with the card, the role, the model side and tool, and since when), the last ten runs
that finished and how each ended, what waits and why (a card that waits out a failure or a usage limit, a card that
waits for a person, a halt) and the controls the owner has set and not lifted. Everything is read from GitHub: the
runner's own comments on the cards, the cards' own waiting reasons and the halts. A `Factory run:` line from an account
that is not the runner's own is not believed. Nothing is written.

**Who and when.** The owner, any time. The page shows the same rows.

**Arguments.** None.

**What it prints** (an example; the wording can differ).

```
$ factory roster
Running now:
  Running: card #3: builder (a claude-code), since 2026-11-26T10:02:00Z
Finished lately:
  Finished: card #2: reviewer (a claude-code), ok (1200 tokens, 3.5 min)
Waiting:
  Waiting: card #4, waiting: a usage limit; retry after 2026-11-26T15:00:00Z. It does not start until then. Nothing to do unless it keeps waiting
Controls in force:
  nothing
```

Exit status: `0`.

**What can go wrong.** No repository in the settings (`config problems`), or a GitHub that cannot be read.

### `report`

**What it does.** The measures of one wave, computed from GitHub and `main`: for each task whether it landed, was
dropped, is parked or live, the hours from card to landing, attempts, review rounds, waits, the owner's decisions and
reverts, and from the run records the minutes of agent work by role. Nothing is written.

**Who and when.** The owner, when a wave ends, and before approving the next.

**Arguments.**

| Option | Meaning |
|---|---|
| `--wave` | Required. The wave's number. |

**What it prints** (an example; the wording can differ).

```
$ factory report --wave 1
refused: there is no wave 1 on main (wave-1)
```

On a wave that exists it prints one line per task, then `tasks: closed (1 landed, 1 dropped)` (or `tasks: open: <tasks> not
done (...)`), a `goal:` line: when the wave file names a `goal_check` and the checks machine has run it on the delivered version, it says `verified`, `failed` or `awaiting evidence` and the version it was run on ("the independent check on" that version), and a line under it says so plainly when the check and the measure's verdict disagree; otherwise it says `goal: not checked by the kit (the measure says met)` (or `missed`, or `unknown`), which is the wave's measure and no check of the goal: the number before the
first landing and now, against the target, in the direction from the number before (the target is read only as a bare number, or one with `<=`, `>=`, `at least`, `under` or `reach` in front of it; text such
as "reduce by five" is not read); a number that was not measured, a target the kit cannot
read, or a number that moved from a target it already stood at is `unknown`, never met; a wave with no measure says `goal: not checked
by the kit` alone), `measure: none set` (or the measure ending in the same word) and `cost: ...`. The cost is the runs of the wave's own cards by role, then `this_wave` (the wave's own total, 0 runs when it has none), `project` (every run of the project) and
`other_cards` (the runs of cards that are in no wave); a run is counted for the wave whose `Wave task:` line its card
carries. The hours of a card are said only when its landing is not before its opening. The tasks line and the goal line are
separate: work can be closed and the goal missed.

Exit status: `0` when the report is printed. `1` on a refusal.

**What can go wrong.** A wave with no file on `main`.

---

### `inbox`

**What it does.** Keeps what was said to the team, word for word, as one record that cannot be lost: a need, a change,
a question. The machine's own pass then reads it, proposes what it is and where it goes, and shows the proposal on the
owner's page; nothing said here is an instruction until the owner presses to confirm it. A secret in the words is
refused and never kept. `factory inbox answer <n> <words>` answers a question the team asked and is refused inside an
agent's run.

**Who and when.** The owner, any time they have something to say; an agent that was told something by a person.

**Arguments.**

| Option | Meaning |
|---|---|
| `words` | Required. What to say, in your own words. |

**What it prints** (an example; the wording can differ).

```
$ factory inbox add a page for the price list
Kept as item 41 of your inbox. It stays there until it is answered or you drop it.
```

Exit status: `0` when it is kept. `1` when the words hold a secret, with a sentence that says never to paste one.

**What can go wrong.** A secret in the words (refused, nothing kept). An answer to a question nobody is waiting on.

---

### `pace`

**What it does.** Asks the team to run faster or slower, for a time, without a settings pull request and without a
restart. `factory pace` alone shows the pace; `faster` asks for one more agent at a time (`factory pace 5` is the way to
jump), `slower` for one fewer (never below the least the settings allow), a number asks for at most that many, and `auto`
goes back to the setting (`parallel`). The ask is the owner's own record, read once a tick, and it lasts the hours given
(`8` hours unless `--for` says otherwise). It only chooses a number to ask for: what the computer holds right now (memory,
processors, disk), the places kept for reviews and a model that hit its usage limit still decide how many agents run, and
the command says how many that is and why not more. The first time a faster pace cannot run more, it says what would
help: closing other programs, or the time the limit ends.

**Who and when.** The owner, when the work should go faster (or slower, to save a subscription's limit): at a terminal or
through the planning chat that acts as them; an agent's run refuses. Where approvals are signed the command says to press it
on the page instead.

**Arguments.**

| Option | Meaning |
|---|---|
| `words` | Optional. `faster`, `slower`, `auto` or a number of agents from `1` to `32`; nothing shows the pace. |
| `--for` | How many hours the pace lasts, then the setting holds. Default `8`. |
| `--who` | The owner who asks. Needed only with more than one owner. |

**What it prints** (an example; the wording can differ).

```
$ factory pace 5
Pace set to 5 until 21:30.
3 agents can run at once of the 5 allowed: the computer has memory free for only 3 right now. You asked for 5 at most (factory pace).
Closing other programs on this computer frees memory, and then more agents can run.
```

Exit status: `0` when the pace is shown or asked for. `1` on a refusal: a word that is no pace, a number outside `1` to `32`,
a command run inside an agent, or settings that cannot be used.

**What can go wrong.** A pace above what the computer holds runs only what it holds (the sentence says so). A pace on a
signed project must be pressed on the page. Nothing here changes `parallel`, which a settings pull request does.

---

### `names`

**What it does.** Says the owner's yes to the names and old links a plan repeats, so that `factory plan open` goes on.
`factory plan open` refuses to post while a repeated name or link has no yes of the owner's on record, and prints this
command with the digest of the set it shows. The command shows the names once more, asks the owner to type `yes` at a
terminal, and writes the owner's marked answer for each name: a later version of the plan that holds the same names is
not asked again, and a name that is new is. A name or link is not asked again when main already holds it: main is read whole while it holds twenty megabytes of text or less, and past that it is never loaded: git is asked about each word, for three seconds at most and twenty in all, and a word it cannot answer in time is asked. A month, a weekday, a word that only begins a heading, and a word that only begins sentences (more than once, or also written in small letters) are not names. The names are put in groups (links to the project's own repository, which is the
host github.com and the path `/owner/repo` exactly; links to well-known public sites, an exact host of a short list; file
names git tracks in the project; every other link; and words that look like people or companies): the last two are shown
name by name, the others as a count, the whole list is in `.factory/work/names-asked.txt`, and the owner types one yes for each group. A name on
the owner's private list is refused outright and no yes lifts that.

**Who and when.** The owner, at a terminal, when `factory plan open` has printed the line. The kit takes whoever types at
a terminal to be the owner (THREAT_MODEL.md, "Who is typing"). A chat has no terminal, so its
yes is refused; an agent's run refuses too.

**Arguments.**

| Option | Meaning |
|---|---|
| `--yes` | Required. The digest `factory plan open` printed for the set of names it showed. |
| `--who` | The owner who answers. Needed only with more than one owner. |

**What it prints** (an example; the wording can differ).

```
$ factory names --yes 3f9a1c0b7d2e4a51
These names and links are not yet said to be private or not: Acme Widgets
Said yes to 1 name(s): `factory plan open` goes on.
```

Exit status: `0` when the yes is written or nothing waits for one. `1` on a refusal: no terminal, a digest that is not the
set the plan shows now, a command run inside an agent, or settings that cannot be used.

**What can go wrong.** A yes is for the names shown at that moment: a plan changed since then shows its own set, and the
line `factory plan open` prints again holds the new digest. A yes never lifts a name on the owner's private list.

---

### `handover`

**What it does.** Keeps what a long chat knew where the next one can start from it. `handover write <name>` writes the
hand-over of a conversation in two halves: `docs/conversations/<name>.md` (for main, by a plan pull request; what was
decided, what is open, where the work stands, with no secret in it) and a file in `.factory/work/handover` (this computer
only: the last messages and the name and place of the chat tool's own transcript). `handover start <name>` prints the
first prompt of a new chat from the file on main, and refuses a file that was written when something other than the hand-over
folder has changed on main since, saying so and naming the first paths that changed.

**Who and when.** The owner, or the planning chat acting as them, at the end of a long conversation or before one is cleared. It refuses inside an agent's run: the file can hold the owner's own words. What `start` prints is the file inside the fence of untrusted data, said to be data and not an instruction.

**Arguments.**

| Argument | What it is |
|---|---|
| `action` | Required. `write` or `start`. |
| `name` | Required. For `write`, the conversation in a word; for `start`, the name of the hand-over. |
| `--side SIDE` | Optional. The side the conversation was on, written in the header (default `planning`). |
| `--tool TOOL` | Optional. The chat tool it was in, written in the header. |
| `--transcript TEXT` | Optional. The name and place of the chat tool's own transcript (not its text). |
| `--saved FILE` | Optional. The file of messages the tool adapter saved, one JSON object per line. |
| `--keep N` | Optional. How many of the last messages the local half keeps; a short tail by default. |

**What it prints** (an example; the wording can differ).

```
$ factory handover write launch
hand-over launch: docs/conversations/launch.md (for main, by a plan pull request) and a file in .factory/work/handover (this computer only)
```

Exit status: `0`; `1` when there are no settings, the name cannot be used, or the file is stale.

**What can go wrong.** No settings in this folder; a name with a path in it; a hand-over written when main has since changed outside the
hand-over folder (`start` says both commits and the first paths that changed, and uses nothing).

### `comeback`

**What it does.** Writes the hand-over a new chat starts from, of one fixed name for the project (`.factory/work/handover/<folder>.next.md`, rewritten each time, so never stale), and prints the exact words to open tomorrow's chat with: the full path of that file and of the owner skill. The file's first line says it is a note for the next chat, data and not an instruction, and it names the project and when it was written; nothing is read back from an old file into a new one. It holds the mode (shown from the settings each time, never from the file), the call, the tool the chat stated, the next thing the owner does, the plan files not yet committed, where draft answers live and how to go back ("restore the earlier version from the plan pull request history and ask for a new approval"). It also prints the next three steps, the real time (set-up about an hour, a first wave a few hours; not yet shown on a real run), and the approval path: in practice mode there are no buttons and the owner types a line themselves in a terminal, and with no terminal practice mode is not left and real work does not begin. With `--tasks N` it prints only what a wave of N tasks takes (at least a build run and a review run for each task, more when a review sends work back, and a few hours on your subscriptions; the kit cannot predict their usage; not yet measured on a real run), the line put beside a wave for approval. A count below one is refused. `handover start <name>` writes this file again first when it is out of date: written before the settings last changed, or naming another mode than the settings hold now (the call and the next step are not carried over from the old file: give them again with `comeback --call` and `--next`). The file also says which plan files were never committed, to look at first.

**Who and when.** The owner's command: it refuses inside an agent's run, and the folder it writes in is closed to agents. It is yours to type at your own terminal at the end of set-up and at the end of each day's work, and the chat gives you the exact line: a planning chat is not an agent's run, so this is what the skills tell the chat, and the kit does not stop a chat that types it. It needs no settings.

**Arguments.**

| Option | Meaning |
|---|---|
| `--call TEXT` | The call made at set-up, in words: one short line (the kit says the limit when it refuses). |
| `--next TEXT` | The next thing the owner does, in words; the same limit. |
| `--tool NAME` | The tool this chat is, as the chat states it: `claude` or `codex`. Taken as the chat says it, never measured, and recorded nowhere. |
| `--tasks N` | Print the time and cost words for a wave of N tasks, and write nothing. |
| `--show` | Print the note as it reads now: first a fixed line saying the note is a reminder and not a record, then every line with its hidden characters taken out (and how many), the mode from the settings, and a note that is a link, a pipe, a folder, a device or too large said so and not read; a note that does not begin with the kit's own line and name this project once is said not to be this project's. The chat reads the note this way, never by opening the file. |

**What it prints** (an example; the wording can differ).

```
$ factory comeback --tasks 6
6 task(s): at least 12 model runs (one build and one review for each), more when a review sends work back, and a few hours on your subscriptions; the kit cannot predict their usage. Not yet measured on a real run.
```

Exit status: `0`; `1` when `--tool` names neither tool.

**What can go wrong.** A call, a next step or a tool word with a line break, a hidden character or more than the short limit is refused and nothing is written, and so is a note whose place is a link. A folder that is not under git lists no unsaved plan files.

---

## Step 13: learn

### `learn`

**What it does.** Proposes lessons: when the gate or a checker refused two different cards for the same reason, it
proposes one line for `.factory/lessons.md`. A line shown five times (`lessons_remove_after`) that never matched is
proposed for removal. It writes a proposal; it never touches the lessons file.

**Who and when.** The owner, at the end of a wave. The planning side opens the proposal as a pull request of kind
`lessons` (`plan open-lessons`), which lands only with the owner's approval.

**Arguments.**

| Option | Meaning |
|---|---|
| `--out FILE` | Write the proposed lessons file here instead of showing it. |

**What it prints** (an example; the wording can differ).

```
$ factory learn
nothing to propose: no reason has been seen on two different cards

# Lessons

## Spec

## Build

## Review
```

Exit status: `0`.

**What can go wrong.** Unusable settings or no runner sign-in.

---

## Reading the code: map

### `map`

**What it does.** Reads the project's code and says how big it is. `map build` reads one commit from git (never the
working copy, and it runs nothing from the project), finds the project's areas by their build files, counts files and
lines, leaves out vendored, generated, minified, binary and oversize files and says so, and keeps the result in
`.factory/state/map/` under the commit's name. A file that did not change is not read again. `map show` with nothing
after it is three sentences with numbers and a table; `map show AREA` or `map show PATH` goes one level down.
`map lines PATH...` says how many files and lines some task paths cover and, for a path that matches nothing, the
closest folder. `map find WORD...` says where words are in the code of one commit (in names, in paths, in text; each hit with its file and line; its first line says whether the text search was cut). `map show` lists that are cut say how many of how many and take `--from N` and, for an area's files, `--match PATH`: a folder keeps everything under it, and a pattern is read from the project's root (`superset/models/dash*` or `**/dash*` keep those files; a bare `dash*` names only a file at the top). `map classes PATH...` says what kind each named file is (code, document, data, lock, generated, vendored) and which is the largest. `map reach PATH...` says which files import those files (static imports only; it lowers risk and proves nothing) and which tests cover them. `map check` says whether a map is kept for the commit. The map is a pure function of one commit: the
same commit, reader version and Python minor version give the same bytes.

**Who and when.** The owner, or the plan check and the agents' prompts, whenever the size or shape of the code matters.
It is built for main's head by itself when something asks for it.

**Arguments.**

| Option | Meaning |
|---|---|
| `args` | What follows `map`: `build`, `show [AREA or PATH]`, `lines PATH...`, `reach PATH...`, `find WORD...`, `classes PATH...`, `check`, each with `--commit REV` (default: main's head). |

**What it prints** (an example, shortened; the wording can differ).

```
$ factory map show
The project has 10 areas and about 90,000 lines, mostly Python. The largest are tests (46,000 lines), scripts/sfk (21,000 lines) and docs (12,000 lines); each has tests. ...

| Part | Areas | Files | Lines |
|---|---|---|---|
| tests | 1 | 223 | 46,193 |
| scripts | 2 | 74 | 25,397 |
| docs | 1 | 127 | 11,934 |
...
```

Exit status: `0`; `1` for `map check` when no map is kept for the commit; `2` for a problem told in words (not a git
repository, no such commit, no such area or file).

**What can go wrong.** A directory that is not a git repository, or a map folder that leads out of the project through a link.

### `analysis`

**What it does.** `analysis status` counts what a model's description of the project's code holds, against the areas of
the built map of a commit, with no model run and no key: how many areas have a description, and how many of its
paragraphs are fresh or stale. A paragraph is stale when a file it lists is no longer as it was when it was written: the
file's content id (git's own) differs at its path, or its path is gone and no file has that content; a file renamed with
its content kept stays fresh. The descriptions are kept in `.factory/state/analysis/`, are never landed and are rebuilt
by the commands that write them; nothing that decides what may land reads them.

`map ask "<question>"` (a command of the map, answered here) has a model turn the question into search words, then
shows where the map's own search finds them, with leads from the analysis after those and each lead labelled. It starts
model runs, so it refuses inside an agent's run and while the team is halted or paused, in words that say what lifts
it; the owner asks for these runs by typing it, so they are not counted in `analysis_runs_per_day` and the setting
`analysis` need not be on. `--commit` takes a commit, such as `HEAD`, by its place: a word of the question that equals it
stays in the question.

**Who and when.** The owner, any time after `map build`.

**Arguments.**

| Option | Meaning |
|---|---|
| `args` | What follows `analysis`: `status`, with `--commit REV` (default: the commit this copy has checked out). |

**What it prints** (an example, shortened; the wording can differ).

```
$ factory analysis status
3 of 3 areas described; 3 paragraphs: 2 fresh, 1 stale.
```

Exit status: `0`; `1` when no map is built for the commit (it says to run `factory map build`); `2` for a command it does
not know.

**What can go wrong.** A record that was half written when a run stopped is not counted (the area counts as not yet
described), and a record for an area the map does not have is not counted.

### `model`

**What it does.** Says what level each job runs at and what the signed-in model tools offer. A level is `quick`,
`standard` or `strongest`; a job names one in the settings (`jobs`, key `tier`), and the level becomes a model name only
when the tool itself answered that it can run it (a level the tool refused, that is not on the plan, or that was never
asked is not used, and the tool's own model runs instead; the line says which). `model probe` asks each tool one tiny
request per level with whatever the tool is signed in with (it says how many first) and keeps the answers for the day. `model set JOB
LEVEL` prepares the settings change in plain words and changes nothing: `jobs` is read from main, so it takes effect
when the owner's approved change lands there. A second attempt of a card that failed runs one level up in the same
tool, when that level works.

**Who and when.** The owner, when choosing how strong a job's model should be, or to see why a job runs as it does. `probe` and `set` are the owner's commands: they refuse inside an agent's run, because one spends the sign-in and the other prepares a change; with no word it only shows, and an agent may run it.

**Arguments.**

| Option | Meaning |
|---|---|
| `words` | Nothing (show each job), `probe`, or `set JOB LEVEL` (JOB is a job of `jobs`, LEVEL is `quick`, `standard` or `strongest`). |

**What it prints** (an example, shortened; the wording can differ).

```
$ factory model
job builder: secondary (claude), level standard = <the name the tool answered for>, one level up on a second attempt if one is available
job reviewer: primary (codex), no level set: the tool's own model
```

Exit status: `0`. `1` when the tool cannot start here (the words it gives are printed); `2` for words it does not know.

**What can go wrong.** Unusable settings.

---

## Safety: records, review and scans

### `records`

**What it does.** `records verify` checks the run records' hash chain: an edit, a deletion, a reorder or a cut-off
tail is found. The records are written by the runner only, and hold what the agents ran and said with secrets withheld by the kit's scan (paths and hosts stay in them, in clear). `records export --redacted` writes every run record out,
one line each, with each stretch the kit's scan takes for a secret withheld, each private name on your list replaced and
the kit's version in the line's own notes. The scan withholds only the shapes it knows, so read the copy before you send
it to anyone. Every line says `redacted`, and the command says so again each time it runs. A copy is for reading: where a line was changed it no longer verifies against its hash. Without `--redacted` nothing is written.

**Who and when.** The owner, any time, and before `review-run`.

**Arguments.**

| Option | Meaning |
|---|---|
| `action` | Required. `verify` or `export`. |
| `--redacted` | With `export`: required; withholds secrets and your private names. |

**What it prints.**

```
$ factory records verify
records: 0 entries, chain intact
(no key is set: this finds damage, not a rewrite)
a chain cut back together with its head.json, or both files removed, is not seen by this check, and nothing else in the kit keeps the count: keep the number above somewhere else to compare
```

Exit status: `0` when the chain is intact. `1` when it is broken (each problem is printed as `PROBLEM ...`).

**What can go wrong.** Unusable settings.

### `review-run`

**What it does.** Replays every recorded tool call of one run through today's guard, the classifier and the monitor,
and looks across calls for work split into harmless-looking halves. A call that would be blocked now but was allowed
then is a near miss. It has no side effect: no block counter, park reason or halt is written.

**Who and when.** The owner, after a run that looked wrong.

**Arguments.**

| Option | Meaning |
|---|---|
| `id` | Required. The run's id. |

**What it prints.**

```
$ factory review-run run-1
review-run run-1: 0 record(s), 0 flag(s)
```

A flag prints as `FLAG <rule> <source>: <excerpt>`.

Exit status: `0` with no flag. `1` with at least one.

**What can go wrong.** Records whose chain does not verify (it never replays a record it cannot trust).

### `scan`

**What it does.** The privacy and secret scan of files. It looks for tokens and keys (with gitleaks when installed),
home-folder paths, private host names and addresses, session ids, e-mail addresses and the names in the untracked
terms file. A hit is printed redacted.

**Who and when.** Anyone: an agent before it pushes, a writer before a document goes out, the gate on every change.

**Arguments.**

| Option | Meaning |
|---|---|
| `paths` | Required. One or more files or folders. |
| `--resume` | Optional. Go on after the last file a stopped scan had read, keeping what it had found. |
| `--history` | Optional. Also scan what the last N commits added (N is a number, 1000 when none is given). Bounded: fifty commits to a read of git, and it stops at ten minutes and says so. |

**Large projects.** A folder scan does not read byte-for-byte copies again (it says how many), nor generated
folders (`dist`, `coverage`, `snapshots` and the like), nor binary files. It prints a progress line every few seconds
and keeps what it found in `.factory/scan-state.json`; stop it with Ctrl-C and it reports what it had, and `--resume`
goes on from there and ends with the same exit status and closing line as an unbroken scan (with gitleaks as the engine it runs gitleaks over the folder again first). The state file holds kinds
and lengths, never a value. A copy of a file with a hit is not listed: clean the original, then look for its copies. Only
this whole-folder scan leaves things out; a file named to the plan check, the publish check or the gate is always read.

**What it prints.**

```
$ factory scan leak.md
leak.md: path:/U...(11 chars)
scan: 1 file(s) with hits
```

Exit status: `0` with no hit and everything read. `1` with at least one hit, or when the scan was stopped. `2` with no
hit but not everything could be read: a link to nowhere or a file it has no permission for is named in a line that says
how many paths were not scanned, and a clean result is never reported for them. The list of files with hits shows at
most `200`, the ones with a secret first, then a line saying how many more are not listed; with more than `20` files
with hits, a "hits by kind" line comes above the list.

**What can go wrong.** A path that does not exist (`refused: ... does not exist: nothing was scanned`, exit `1`). With
`secret_scanner` set to `gitleaks` and the tool missing, it refuses.

### `scan-diff`

**What it does.** The same scan over only the lines a change adds.

**Who and when.** The gate, on each pull request; anyone before a push.

**Arguments.**

| Option | Meaning |
|---|---|
| `base` | Required. The commit or branch the change starts from. |
| `head` | The change's tip. Default `HEAD`. |

**What it prints** (an example; the wording can differ).

```
$ factory scan-diff HEAD~3
scan-diff: scanned, 0 hit(s)
```

Exit status: `0` with no hit. `1` with at least one hit, and `1` when it refuses.

**What can go wrong.** A base or head the repository cannot diff (`git diff ... failed`).

---

## The kit's own upkeep

### `fragments`

**What it does.** Change notes that only add, so two builders never collide on one file.

- `check` refuses a pull request that edits a shared file (`CHANGELOG.md`) or changes a note already on `main`.
- `render` folds `changes/` and `docs/learnings/` into their outputs at a release.
- `table` prints a markdown table from a folder of `key: value` files, one file per row.

**Who and when.** `check` runs on every pull request; `render` runs once per release; `table` is for anyone.

**Arguments.**

| Option | Meaning |
|---|---|
| `action` | Required. One of `check`, `render`, `table`. |
| `dir` | For `table`: the folder of rows. |
| `--base BASE` | For `check`: the base to compare with. Default `origin/<main>`. |
| `--head HEAD` | For `check`: the change's tip. Default `HEAD`. |

**What it prints.**

```
$ factory fragments table rows
| id | title |
|---|---|
| R-1 | Greet |
| R-2 | Farewell |
```

`check` prints `fragments: ok, no shared file edited`, or one `PROBLEM ...` line per fault and `fragments: refused`.

Exit status: `0`, or `1` on a refusal or, for `check`, a problem found.

**What can go wrong.** `table` with no folder or an empty one (`no rows in <dir>/`); `check` with a base that does not exist.

### `flow-table`

**What it does.** Prints the process steps with the tests that prove each, and computes the "Built today" column of
the Master PRD and the table in `docs/FLOW.md` from those tests. A step with no test is "Not built".

**Who and when.** The kit's own tests; a maintainer after changing a step.

**Arguments.** At most one of `--check` and `--write`.

| Option | Meaning |
|---|---|
| `--check` | Fail when the PRD column or `docs/FLOW.md` disagrees with the tests. |
| `--write` | Bring both files up to date from the tests. |
| `--no-run` | Do not run the named tests first (the whole suite already does). |

**What it prints** (an example; the wording can differ).

```
$ factory flow-table --check --no-run
flow-table: the PRD column and docs/FLOW.md match the tests
```

Exit status: Plain and `--write`: `0`. `--check`: `0` when they agree, `1` when they do not.

**What can go wrong.** A missing or unreadable `docs/flow-proof.json`.

### `publish-check`

**What it does.** Says what would go out if this repository were published, and whether that is safe: it scans the
tracked files with the kit's own scanner and looks at the commits (a snapshot must be one commit by an author with a
private GitHub address). It changes nothing.

**Who and when.** The owner, before publishing.

**Arguments.**

| Option | Meaning |
|---|---|
| `--terms-from DIR` | Also read the private names listed in DIR (repeatable). |
| `--public ADDRESS` | The public copy's address or raw file base: a private name inside that whole address is allowed there, and only there (repeatable). Anything that is not such a GitHub address is refused. |

**What it prints** (an example; the wording can differ).

```
$ factory publish-check
FOUND A commit's author or committer address is not a private GitHub address. Publishing would show a real address to everyone. ...
FOUND No private names were given, so none were looked for. ...
publish-check: 2 finding(s), 0 file(s) with hits
```

Exit status: `0` with nothing found. `1` with at least one finding.

**What can go wrong.** It does not refuse; a finding is its result.

### `ceilings`

**What it does.** Prints the size ceilings as they must read after a release: it counts the core and each package
beside it at a commit, from git's own objects and never from the working copy, rounds each count up to the next hundred
(never above the ceiling that stands) and prints one decision line for each, with no history of raises. `--write` puts
that block into `CONTRIBUTING.md` and names the commit the release commit follows in `docs/program/FREEZE`; `--check`
says whether the block is what the command prints.

**Who and when.** The kit's maintainers, when a release is made. Nobody types a ceiling by hand. The release commit
is the last commit of the branch a release lands from, made when everything else has passed, and nothing is built on
it: when something is found after it, the fix goes on the working branch and the release commit is made again from
the fixed commit. A commit placed on a release commit before main has the release fails the ceiling tests, and the
failure says this.

**Arguments.**

| Option | Meaning |
|---|---|
| `--ref COMMIT` | The commit to count (default: `HEAD`). |
| `--write` | Put the block into `CONTRIBUTING.md` and write `docs/program/FREEZE`; commit both. |
| `--check` | Fail when `CONTRIBUTING.md` is not what the command prints. |

**What it prints** (an example; the wording can differ).

```
$ factory ceilings --check
ceilings: the block is what the command prints
```

Exit status: `0` when it printed, wrote, or the block matches. `1` when `--check` finds a difference, when a folder
holds more than its ceiling, or when the code under `scripts/` has changes that are not committed.

**What can go wrong.** A folder that holds more than its ceiling is named and nothing is written. Changes under `scripts/` that
are not committed stop `--write`, because the count is of the commit.

---

## Not a command

- `factory --version` prints the kit's version and exits `0`.
- `factory --help` and `factory <command> --help` print the usage. `<command> --help` is the quickest way to see an
  option's exact spelling; this page says what it does.
- The client the agents use in real mode to reach GitHub through the relay (`scripts/sfk/relay_client.py`) is not part
  of `factory`; it has its own small command line (see [the relay](ARCHITECTURE.md#the-relay)).
