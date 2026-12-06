# Documentation

> **Kilburn**: From functional spec to finished software.

This page gets you to the document you need: it is the index of Kilburn's documents. Each row says what a page is for
and who reads it: the **owner** (the person who approves work and holds the accounts), an **engineer** (who sets the kit
up and works with it) or a **maintainer** (who changes the kit itself). To find a thing, start at the group that matches
what you are doing.

| Document | What it is for | Who reads it |
|---|---|---|
| **Start here** | | |
| [POSITIONING.md](POSITIONING.md) | What Kilburn is: the name, the tagline, the problems it answers and what it does about each; the one source the other documents quote. | owner, engineer |
| [QUICKSTART.md](QUICKSTART.md) | Watch the whole flow on your computer with nothing real behind it, then set Kilburn up on a project. | owner, engineer |
| [FIRST-DAY.md](FIRST-DAY.md) | The first lines for a new conversation in each tool, how to come back the next day, and two projects on one computer. | owner |
| [FIRST_HOUR.md](FIRST_HOUR.md) | One practice card on a practice repository, from nothing to landed, with every command. | owner, engineer |
| [PRACTICE.md](PRACTICE.md) | One practice card and a recovery exercise on a throwaway private repository, with the command that writes down what the run showed. | owner |
| [INSTALL.md](INSTALL.md) | Copy the flow skills into the folder a model tool reads them from. | engineer |
| [FAQ.md](FAQ.md) | Short answers to the questions a careful engineer and a non-technical owner ask first. | owner, engineer |
| **How it works** | | |
| [HOW-IT-WORKS.md](HOW-IT-WORKS.md) | The process from set-up to production, step by step, and the paths that are not the planned one. | owner, engineer |
| [FLOW.md](FLOW.md) | The steps of the flow in the agreed numbers, each with the tests that prove it. | engineer, maintainer |
| [RUNNER.md](RUNNER.md) | The facts the runner reads each pass and the stages a card moves through. | engineer, maintainer |
| [ARCHITECTURE.md](ARCHITECTURE.md) | How the kit is put together, in pictures and the tables behind them. | engineer, maintainer |
| **Guides** | | |
| [EXISTING-PROJECTS.md](EXISTING-PROJECTS.md) | Bring a project you already have: what the kit does with it today and what it only counts. | owner, engineer |
| [DEMO.md](DEMO.md) | Show Kilburn taking over a half-built project to a design partner, on a throwaway copy, step by step. | owner |
| [LARGE-PROJECTS.md](LARGE-PROJECTS.md) | What the kit does when a project is too large for an agent to read, and what it does not do. | engineer |
| [PACKS.md](PACKS.md) | Add your team's own skills, conventions, servers, test runners and words, without changing the kit. | engineer |
| [MACHINE.md](MACHINE.md) | Run the checks machine in your own cloud account. | owner, engineer |
| [INFRA.md](INFRA.md) | What the factory does with your AWS and Cloudflare resources, what you approve and what is refused. | owner, engineer |
| **Reference** | | |
| [COMMANDS.md](COMMANDS.md) | Every command: what it does, who runs it, its arguments, what it prints and what can go wrong. | engineer |
| [SETTINGS.md](SETTINGS.md) | Every setting: its default, its allowed values, who reads it and what a wrong value costs. | owner, engineer |
| [FORMATS.md](FORMATS.md) | Every file and mark the kit reads or writes, field by field. | engineer, maintainer |
| [SKILLS.md](SKILLS.md) | The flow skills, one for each job of the process. | engineer, maintainer |
| [MODULES.md](MODULES.md) | What each file of the code is for. | maintainer |
| **Safety and limits** | | |
| [FAULTS.md](FAULTS.md) | The faults the kit is built to prevent, the part that stops each and the tests that hold it. | owner, engineer |
| [CODEX.md](CODEX.md) | Which controls are enforced, advisory or not in place for each model tool. | engineer, maintainer |
| [TWO-ACCOUNTS.md](TWO-ACCOUNTS.md) | Working with two GitHub accounts: the setting, the three keys and what Kilburn tries. | owner |
| [REAL-RUN.md](REAL-RUN.md) | What only a real run can show: what is tested against stand-ins and what is not. | owner, engineer |
| [KNOWN-ISSUES.md](KNOWN-ISSUES.md) | What is known to be wrong in this release, how serious it is, what to do meanwhile and the version planned to fix it. | owner, engineer |
| **The project** | | |
| [ROADMAP.md](ROADMAP.md) | The versions after 0.9.2 (beta), the known issues each is planned to close, and what 1.0 needs. | owner, engineer |
| [COMPARISON.md](COMPARISON.md) | How the kit compares with other tools for running coding agents. | owner, engineer |
| [WHY_IT_WORKS.md](WHY_IT_WORKS.md) | The published practices each rule comes from, with their sources. | engineer, maintainer |
| [DESIGN.md](DESIGN.md) | The design record of the v0.4 target: what was planned, built and dropped. | maintainer |
| [LEARNINGS.md](LEARNINGS.md) | What the first project taught. | maintainer |
| [PUBLISHING.md](PUBLISHING.md) | The steps to make the kit public without publishing its past. | owner, maintainer |

## How these pages are written

This section is the one standard every published page of Kilburn follows: the five kinds of page, the headings each
kind carries in order, the words used for each thing, and the home of each fact that more than one page states.
`tests/test_doc_structure.py` holds it, and says in its own words which parts: the words refused in the last column of "One word for each thing" are held in the phrase the standard means (a common noun such as "batch", "server" or "author" is refused only where it stands for a wave, the checks machine or the builder); "deploy" as a noun, "job" for a task and "stage" for a step are a writer's rule only, because honest sentences use those nouns.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder;
`$KIT` is the folder the kit was cloned into.

### The five kinds of page

Every published file is one of five kinds; the table in `tests/test_doc_structure.py` lists each file with its kind, and
a new file not in that table fails the test.

| Kind | What the reader does with it | Files |
|---|---|---|
| Front | Learns what Kilburn is and decides whether to use it | `README.md` |
| Guide | Does something, step by step | `INSTALL-FOR-CHATS.md`, QUICKSTART, FIRST-DAY, FIRST_HOUR, PRACTICE, INSTALL, EXISTING-PROJECTS, DEMO, MACHINE, PUBLISHING, `CONTRIBUTING.md` |
| Reference | Looks a thing up | COMMANDS, SETTINGS, FORMATS, PACKS, SKILLS, MODULES, FAULTS, FAQ, CODEX, RUNNER, REAL-RUN, KNOWN-ISSUES, this index, the READMEs of `docs/learnings/` and `docs/plan/` |
| Explanation | Learns why it is so | HOW-IT-WORKS, WHY_IT_WORKS, FLOW, ARCHITECTURE, COMPARISON, POSITIONING, LARGE-PROJECTS, `THREAT_MODEL.md` |
| Record | Reads what happened or what was decided, on a date, or what is planned | ROADMAP, `docs/program/` (the PRD, the build ledger, the wave files, the designs, the research, the stress test, the changelog for a release), DESIGN, `docs/history/` |

Kept as given and outside the kinds: `LICENSE`, `NOTICE` and `CODE_OF_CONDUCT.md` (adopted texts); the change notes under
`changes/` (the gate refuses an edit to a landed note) and the fragment rows a parser reads as data (`docs/learnings/`
entries, `docs/history/plan-v0.3/FK-*.md`); `SECURITY.md`, in the
form GitHub expects of a security policy; the folders `.github/`, `skills/`, `packs/`, `teampack/`, `profiles/`, `scripts/`, `cloud/` and `tests/`, which hold the files the kit copies or runs (the skills' vocabulary is held by the skills' own test, `tests/test_w22_vocabulary_skills.py`); `CHANGELOG.md` and LEARNINGS, which only a release writes (`factory fragments
render`); and the README files under `examples/` and `templates/`, which are the content of the starter files.

Three placements are choices. LARGE-PROJECTS is an explanation: what the code map does, what it does not and what was
measured. REAL-RUN is a reference: a list of checks, each in one form. Plans and designs written for a step of the build
(`BUILD-W*`, `DESIGN-*`, DESIGN) are records with an opening line of their own, not a kind of their own: the line says
what the plan is for, its date, its author and its status (planned, being built, or built in a named landing), so the
first line says whether it has happened.

### The headings of each kind, in order

Every page starts with its title (`# ...`), a blank line, the header line `> **Kilburn**: <the tagline>` from
[POSITIONING.md](POSITIONING.md) (records and the kept texts excepted), a blank line, and one or two sentences in the
present tense that say what the page is for and who reads it. Then:

- **Front:** as the README is: what Kilburn does, the pipeline, what you get by situation, the quick start, how it works, existing
  codebases, what you need, project status (the limits, said once), security and where your code goes, the documents,
  how it compares, the roadmap, contributing, and what only a real run can show.
- **Guide:** `## Before you start`; numbered steps (`## 1. ...`), each with the exact command and what you should see;
  `## If something goes wrong`; `## Next`.
- **Reference:** a sentence of scope and the order of the entries (by name, by step, or as the code lists them); then the
  entries, each in the one form the page states at its top (for a command: what it does, who runs it, its arguments,
  what it prints; for a setting: its default, its values, what it changes).
- **Explanation:** a summary of three to five sentences; the body; `## Limits`, said once; `## See also`.
- **Record:** one dated line under the title. For a record: what it is, who keeps it and how to read it ("This is a
  record of <date>: ...", where the date may be a range for a living record). For a plan: "This is a plan, as of
  <date>, for <what>; ..." with its author and its status. Then the record as it was written. History is not rewritten: an old record gets the line and
  nothing else. The PRD and the build ledger are living records and are kept in the words of this standard; the PRD's
  description of the product says what the README says, in the README's words.

A limit is said once, on the page that owns it, and linked from elsewhere; no page apologises for one.

### One word for each thing

In published prose each thing has one name. The words in the last column are refused outside code spans, quotes and
records; a command, a file or a setting keeps its name in code (`factory setup`, `checks_on: runner`).

| Word | What it means | Not |
|---|---|---|
| Kilburn | The product's name | "the software factory kit" |
| the kit | The folder you clone, `kilburn` (`$KIT` on these pages), with its scripts; only the folder takes the name: the Python package and the `factory` command keep theirs | |
| the factory | One project's running system: what the `factory` command controls and the status page shows ("your factory"); never another name for Kilburn | |
| the pipeline | Kilburn's fixed process, from plan to release | |
| step | One of the numbered steps of the flow, as [the steps table](HOW-IT-WORKS.md#the-steps-at-a-glance) lists them | "stage" (for a step) |
| stage | The label a card carries for where it is (`stage/spec`, `stage/done`, ...) | |
| task | One piece of planned work in a wave, with its `task.json` | "job", "ticket" |
| card | The GitHub issue that carries one task | "ticket" |
| wave | One group of tasks the owner approves together | "sprint", "batch" |
| spec | The specification of one task: manifest, contract and acceptance tests ("specification" in full the first time a page names it) | |
| gate | The checks machine's grade of one change, on its exact version | |
| judge | The program that runs a change's acceptance tests in the gate, from a copy of main's files (`judge_cmd`) | |
| test server | A server a pack's recipe starts before a gate's tests can run, such as a database | |
| landing | The checks machine merging an approved change into `main` | |
| release | Moving production to a version staging verified | "deploy" (as a noun for this) |
| owner | The person who decides, approves and holds the accounts | "user", "operator", "human" |
| a person | Anyone with write access acting by hand on GitHub; the page and the cards say "a person" where it need not be the owner, such as lifting a stop or answering a card marked `stage/human` | |
| planning side, building side | The two model families' roles (Codex and Claude Code by default) | "author" |
| role | One agent's part on a card, as the code's role table names it (`spec_writer`, `builder`, `spec_checker`, `reviewer`, ...): which side runs it and which GitHub account it acts as | |
| job | A group of roles that share one model setting under `jobs` (`spec_writer`, `checker`, `builder`, `risky_builder`, `planner`, `reviewer`): which side runs it and which model or level it uses | |
| checker | The building side's second look at a spec, a build or a plan (the roles `spec_checker`, `build_checker`, `plan_checker`), made as the reviewer account; a check is not an approval | |
| builder, reviewer, the account that lands work | The GitHub accounts: the builder and the reviewer (a second reviewer, `reviewer2`, where the risk table asks for two) for the agents, and the account that lands work (`merger`) for the checks machine | "lander" |
| runner | The loop that starts the agents (`factory run`) | |
| checks machine | The loop that tests and lands changes, on your computer or on a machine in your cloud account ("a checks machine in your cloud account" where the cloud form matters, "that sleeps when idle" where that is the point) | "server" (for it), "always-on machine", "CI" |
| guard | The check Claude Code runs before each command its agent runs ("hook" only for that Claude Code mechanism) | |
| status page, the page | The page on GitHub where the owner sees and decides, titled "Factory status page" (if it is not pinned, search the Issues for that title) | "dashboard", "board" |
| settings | The file `.factory/config.json` and its values | "config", "configuration" |
| pull request | A change on GitHub (the kit's printed messages say "PR") | "PR" (in prose) |
| practice mode, real mode | Where agents run: a practice repository, or real work | |
| observe mode | A half-built project before the cut-over (`adoption: observe`): Kilburn's checks report on each change and block nothing; not a place agents run | |
| set-up, set up | The noun, and the verb (`factory setup` is the command) | "setup" (in prose) |
| cut-over | The day Kilburn takes over landing (`factory cutover` is the command) | "cutover" (in prose) |
| go-ahead round | Fresh agents following the documents literally on a frozen copy | "audit round" |
| fault | What Kilburn is built to prevent, and a fault planted on purpose to prove a test can fail | |

Where the glossary on [How it works](HOW-IT-WORKS.md#glossary) and the code's word list (`teampack/glossary.KIT`)
disagree with this table, the code's term stays and the meaning on both is brought into line.

### One home for each fact

A fact stated on more than one page has one home; every other page links to the home or repeats its words exactly, and
a test holds each repetition.

| Fact | Home |
|---|---|
| The name, the tagline and the short description | [POSITIONING.md](POSITIONING.md) |
| What is built, what is not, the version and the limits | [the README's project status](../README.md#project-status) |
| What each mode needs | [the README's what you need](../README.md#what-you-need) |
| The rule for a clean go-ahead round, with its date, and each round's figures | [the build ledger](program/BUILD-LEDGER.md#go-ahead-rounds) |
| The steps, their numbers and the tests that prove each | [FLOW.md](FLOW.md) |
| Each setting's default | [SETTINGS.md](SETTINGS.md) |
| Each command and its options | [COMMANDS.md](COMMANDS.md) |
| What only a real run can show, and how many things | [REAL-RUN.md](REAL-RUN.md) |
| Which controls each model tool enforces | [CODEX.md](CODEX.md) |
| What is planned and not built | [the README's roadmap](../README.md#roadmap-planned-not-built) |
| The size ceiling of the core | [CONTRIBUTING.md](../CONTRIBUTING.md) |
