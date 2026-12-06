# Your first hour: one practice card, from nothing to landed

> **Kilburn**: From functional spec to finished software.

This page gets you one practice card taken from nothing to landed on `main`, in about an hour for the run itself, once the accounts, their keys and the repository exist (we have not measured this on a real first day; expect about an hour, more if a step needs a fix, and several hours the first time for the accounts), with Kilburn set up on a practice repository. It is for anyone who wants to watch Kilburn run on a repository with nothing real in it before using it on a project: a chat does the typing and you approve.

## Before you start

You need five things, and time:

- Two model tools, Claude Code ([its install page](https://code.claude.com/docs/en/setup)) and Codex
  ([its repository](https://github.com/openai/codex)), installed and signed in on a subscription you
  already have.
- GitHub accounts for the agents. This run uses two accounts in all: your own login (account two: it reviews, lands the work and is the runner's sign-in) and one more account (account one, the builder), which needs its own e-mail address; each has a fine-grained token. The kit's default is three in all (a builder account and a reviewing account besides your own login, which then only lands the work), the stronger arrangement; the read-out below says what two loses.
- A GitHub organisation you administer (a free one is enough) and a new practice repository in it, with a README so
  that `main` exists. Not a repository under your personal account: the extra account's fine-grained token can reach only
  its own repositories and those of an organisation it belongs to.
- A Mac or Linux computer (on Windows, WSL) with a terminal, Python 3.9 or newer, `git` 2.31 or newer (2.38 or newer
  keeps an approval across a merge of `main`), `openssl`, and the GitHub command line `gh` signed in as you.
  Keep the kit and the project in folders of the login you run them from: on a computer with more than one login,
  a project in another login's folder is refused by git ("dubious ownership") when a model tool works in it, and the
  files the factory makes there belong to you, not to that login. Clone the project from GitHub into your own folder
  instead: everything the factory does reaches GitHub, and the other login's copy gets it with a pull.
- About an hour for the run itself once the accounts exist (the first time, several hours with the accounts: see below), and nothing real in the repository: you will delete the tokens at the end.

How to get each is in "Things this guide takes for granted" below; nothing else is asked for later.

### Words used here

`factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your
project's folder; `$KIT` is the folder the kit was cloned into (step 2 sets it). A *card* is one piece of work, kept as a GitHub issue. The *status page* is the pinned issue
where you approve. A *wave* is a group of cards; a *gate* is the command that runs the tests and judges a change.
*Practice mode* runs the agents as you on this computer; *real mode* runs real work, on this computer by your
recorded choice (a settings change you approve) or in a container. Every other word is in [the
glossary](HOW-IT-WORKS.md#glossary).

### Read this out first: what you need, how long, and the fewest accounts

A chat that sets this up reads this to you before anything is made, in this order. It starts by running `factory precheck` (it contacts github.com once to see that the network answers),
which says for git, the GitHub tool and each model tool whether it is missing, signed out or cut off by the network, each
with its own sentence and its own next step.

1. **What you need.** The five things above. `factory precheck` shows which you already have.
2. **How long.** The hour is the run itself, once the accounts exist. Making two more GitHub accounts (each with an e-mail
   check, two-factor sign-in, an invitation to accept and a token) takes several hours the first time. That is an
   estimate, and a real first day will settle it.
3. **The accounts: two, as this run uses, or three.** This run uses two GitHub accounts: your own login and one more. The extra account is account one, the builder; your own login is account two, which reviews, lands the work and is the runner's sign-in. Set-up asks "Use two GitHub accounts, not three?": answer `y` (it sets `accounts_pool: two`; see [TWO-ACCOUNTS.md](TWO-ACCOUNTS.md)). The kit accepts two only in practice mode: real work refuses it with "setup: with two accounts, real work needs an account for account two that is not the one you sign in with …" and needs a third identity. With three, your own login lands the work and two more accounts act as the builder and the reviewing account. With two, the factory's reviews are posted under your own login's name, and the separation between reviewing and landing rests on the keys' powers, which Kilburn tests before it starts and again when a key changes. The kit refuses one account in all roles, so a path with a single account is not built. What two loses, against real work: the reviewing agent and the account that lands work act as you on GitHub, a GitHub review from your own login never counts as your approval (you approve on the page or with the typed command), the agents run as you on this computer, and a chat that can use your computer can type an approval for you, so an approval is only as safe as the chat; it is for a practice repository, not a real project. What it keeps: every step of the flow, the guard on the agents and the checks on the exact version. With no extra account at all, `python3 scripts/factory.py demo` walks the whole flow against stand-ins.
4. **The chores, once, in this order, for each account you make** (one in the two-account case, two in the three-account case). The chat reads each out and waits: (a) make the
   account at github.com with its own e-mail address; (b) open the e-mail GitHub sent and click its link; (c) turn on
   two-factor sign-in (Settings, Password and authentication); (d) from your account, invite it to the organisation and give it Write access on the practice
   repository, and, signed in as it, accept the invitation (the token page then offers the organisation); (e) make its fine-grained token
   (the permissions are under "Things this guide takes for granted" below) and copy it when GitHub shows it, because GitHub
   shows it once; (f) keep it where only you read it, never in the chat; (g) note its expiry date: when the token
   ends, make a new one. In the two-account case your own login needs no new account, but it needs a token of its own for reviewing: step 3 says which. GitHub moves its menus now and then; if a name here is not where it says, search the settings page.

### About this run

This is the guide for the first real run. It uses a practice repository, never a real project, because the kit has so far
run against scripted model tools and an in-memory GitHub, and this run is the first to meet real ones (see [what only a real run can show](REAL-RUN.md)).
If a step says something you did not expect, stop there: that is what the run is for, and the section "What to send back" at the end of this page says what
to write down.

If you only want to watch the flow with nothing real behind it, run `python3 scripts/factory.py demo` instead; it takes
about five minutes, up to about eight on a busy machine (measured on four-core Linux machines in November 2026; yours will differ) and needs no account.

The factory's own commands (`demo`, `setup`, `install`, `doctor`, the runner) make git folders. Run them in an ordinary
terminal, or, when the planning tool runs them for you, outside that tool's sandbox: inside a model tool's sandboxed
command runner, git may be refused the folders the factory needs, and the command then fails or needs the sandbox's
permission each time (seen once on a Mac with a tool's sandbox on; [REAL-RUN.md](REAL-RUN.md), item 50).

### Do you need Docker?

Not for this hour: the two model tools do not need a container tool, and practice mode, which this hour uses, needs
none. [What each mode needs](../README.md#what-you-need) says what real work needs, a container included.

### How this guide works

After the installs and sign-ins below, the chat runs the factory commands for you, except the few that are yours to type (listed below). You open the planning tool (Codex) in a new
empty folder, give it the practice project's path, and talk to it. ([The same commands, by hand](#the-same-commands-by-hand) lists them, to run yourself if you prefer;
[the quick start](QUICKSTART.md) runs them by hand.) The planning chat is the tool you open here. Set-up's own list
later names the agents the runner starts: by default Claude Code writes and builds and Codex reviews, so neither judges
its own work; where one family is on both sides, set-up says so in words and says that it judges its own work. It runs the commands, answers the technical questions itself from the
repository, and passes on set-up's questions, which are only those an owner can answer, in plain words, one at a
time:

1. the GitHub repository (owner/name), only when the folder has no GitHub address of its own (a git remote named
   `origin`): this question has no default, and after three empty answers set-up stops;
2. names that must never appear in anything it posts (a name, a company, a client), or none;
3. which tool this chat is, `claude` or `codex` (kept as you say it, never measured);
4. the GitHub name of the account the building AI uses: the extra account, account one (set-up says why there are two accounts, and that they may already exist);
5. the GitHub name of the second account, the one the reviewing AI uses: with two accounts, your own login again, the same account that lands work; with three, the third account;
6. "Use two GitHub accounts, not three?" (the default is `n`): answer `y` if you have exactly two accounts, as this run does, and `n` if you have three. If you answer `n` and the reviewing login is the one that lands work, set-up stops with "that login already has another role: each role needs its own account, so give a different login";
7. the name you will approve under: press Enter to take your own login;
8. practice or real work (this run: practice), asked with where the agents run and each with what it means: a real
   project with no account of its own to land work is told that real work waits, never steered into practice as the safe choice;
9. "When a change is merged here, does anything build or go live by itself?" (`yes`, `no` or `not sure`; not sure counts as yes), and "Can any command of this project, run by an AI here, change or delete something in a cloud account or on a server?" For a practice project with nothing real in it, answer `n`, then type the words it gives you: pressing Enter keeps yes, which ends set-up with a refusal whose ways out are written for an engineer;
10. for a new project whose README does not yet say what it is for, one sentence about it (set-up decides from the
   repository whether it is new; a repository with code is not asked);
11. at "Write it", the phrases you type yourself: "no, nothing goes live here" and, if it asks, "no, nothing here reaches a cloud".

Two accounts are read from your sign-in and not asked: the account that lands work and the GitHub name you are signed in with on this computer (the runner's own sign-in) are both your own login. Only when set-up cannot read your sign-in does it ask them, the account that lands work just before the building AI's account and your sign-in just after the two-accounts question: give your own login to both. A second reviewer for risky changes is not asked either: there is none, so an owner approves instead.

The repository question (is this the repository you mean) asks until you type `y` or `n`, and `n` stops set-up. The chat fills in `factory precheck --loaded FILES,HOOKS,RULES` (how many instruction files, hooks and allow rules its tool loaded, as it states them) and `--tool claude` or `--tool codex` itself; you do not type them.

A project whose settings do not say which tool this chat is has every plan check refused: say which tool this chat is: answer the set-up question for it (or give `tool` as claude or codex in the answers file) and run set-up again so the settings hold it as chat_family; `factory precheck --tool claude` or `--tool codex` only shows what the kit says of that tool and records nothing; or allow one family on both sides. Open Codex, the planning side, as the chat: that is the default. A chat in Claude Code works too, and then Claude writes the plan and Codex checks it.

What to expect from the Codex chat: with Codex's `workspace-write` sandbox it may block the network for the chat, so its `gh` and `git push` calls may each ask you to approve them. Whether it does is for your first real card to show. Approving each of those calls is fine: they are the chat's own, not the agents'.

Set-up says, with its first questions, that practice mode needs two GitHub accounts at least (three is stronger: a builder, a reviewing account and one that
lands work; the setting `accounts_pool` says which, and [TWO-ACCOUNTS.md](TWO-ACCOUNTS.md) says how two work) and that `factory demo` needs none; approving needs a terminal window on your computer, so with none, practice mode is not left.

If `gh` is not signed in, or GitHub has no repository this account can write to, set-up first says so and asks
whether to carry on just to see what it would do, keeping nothing: answer `n`, fix it (`gh auth login`, step 2's
repository) and start again. It asks for your own GitHub login only if it finds no sign-in, and whether the repository holds work to keep only if
it has no code and a long history. Two more come only if they arise: whether one model family may do both sides, and
whether to accept a gate whose tests did not catch the planted fault. Before it writes anything it shows a numbered list of what it found and what it
will do (type a line's number to be asked about it instead), then asks "Is this table right (y/n)" about the table of who runs what (answer `y`), then "Write it" (type `yes`), and, if you said that nothing goes live and that nothing reaches a cloud, asks you to type those two sentences exactly as shown; then it asks whether to send the settings (`yes`). At the three questions "is this the repository you mean", "does anything build or go live by itself" and "can the project's own commands reach a cloud account or a server", pressing Enter alone does nothing: it says "Please type y or n" with what a no does there (for the repository, "Please type y or n (n stops set-up)."; for the other two, that n says nothing goes live here, or nothing here reaches a cloud or a server, and that not sure counts as yes) and asks again. Type `yes`, `no` or, for the last two, `not sure`; not sure counts as yes.

Some things stay in your own hands: running set-up's last line and typing its yes (the chat hands you the line), merging the settings pull request on GitHub, approving on the page (you copy one
line into your own terminal), giving a yes to names, and starting and stopping the two loops. Never ask the chat to do them.

You will have three terminals open: the one you start the chat from (step 3) and the two loop terminals (step 5
sets up the first, step 7 the second). On a Mac, also run `claude setup-token` once yourself and set its token in the two loop terminals (step 1's
note and step 5 say how): without it the agents cannot use Claude Code's sign-in.

**The assistant you chat with acts as you.** It is not one of the factory's agents, and the factory's guard (the check
that watches each agent's tool calls) does not watch it. Approve by running the one line yourself; never ask the chat to
approve, land or release for you. The skills it reads tell it the same, and the merge token, the one that can land work
on `main`, is never in its terminal. Each is one step below; [the same commands, by hand](#the-same-commands-by-hand) lists every command, for anyone who prefers a terminal.

### Who starts what

You talk only to the chat, which is Codex by default, the planning side. It runs set-up and the planning for you, and it
asks you each time something is yours to say. You start two loops yourself, each in a terminal of its own (step 7):
`factory run`, the runner, and `factory machine --loop`, the checks machine. Neither is a model; they are the kit's own
scripts. The runner then starts the agents by itself on each card: Claude Code (`claude -p ...`) writes the specs and
builds and checks them, and Codex (`codex exec ...`) approves the specs and reviews the risky builds. The chat does not start the loops. The chat reaches the other family's tool (`claude -p` when the chat is Codex) once, for the one critique of the Master PRD: it runs
it non-interactively on the exact version and posts the reply on the pull request, so you never carry a message
between the two tools. If Codex's sandbox blocks the network for the chat, you may be asked to approve that command in
Codex; approving it is fine.

The two tools never talk to each other directly. They work through GitHub: pull requests, and the reviews that the two
agent accounts post on them. The checks machine reads those and lands what you approved. The stage list in
[the flow table](FLOW.md) says, for each step, whether you, the planning side, the building side or the scripts act.

### What practice mode protects, and what it does not

A new project is a practice project until you say it is real work. In practice mode the agents run as you, on your
computer. The guard that watches each tool call stops the common mistakes: a push to `main`, a merge, a plain read of a
sign-in or of the approval folder, a pattern that could name one, the owner's commands. A program the agent writes and
runs, or a path it builds up from pieces, gets past a guard that reads commands.

Practice mode does not stop an agent that sets out to read a sign-in on this machine or to approve its own work;
real mode's container is built to stop that; it is tested with scripted tools, not yet run on a real container tool. Use practice mode on a practice repository only.

When you choose real work, set-up says that Kilburn has not yet run on a real project and asks you to type your own yes to "I understand this has not run for real". It asks once for a project and keeps the yes in its settings (`real_understood`); a no keeps the project in practice mode, and a settings file copied from another project that already holds the key skips the question.

The pre-push step that reads what an agent pushes for secrets is a local hook, and an agent's own `git` can skip a local hook (`--no-verify`); the stop that does not depend on the agent is GitHub's own secret scanning with push protection, which you switch on for the repository (Settings, Code security) and which set-up tells you to switch on for an existing project.

A chat that can use your computer can type for you and can read what you can read, so an approval given on this computer is only as safe as that chat. In real mode your approval is your signed click on the page.

So:

- Use practice mode on a practice repository only, with tokens you will delete afterwards.
- Every approval you make in practice mode is marked "practice only" on the page, and the page's first lines say so.

### What real mode needs

Real work needs, besides the five things at the top: a third GitHub account that only lands work, with its own e-mail
address (set-up asks for it as "The account or app that lands work", and refuses your own login there), and for the
container path a container tool and an image. It runs in one of two places
([what each needs](../README.md#what-you-need)). In a container the kit reads back the guard's own record after each run of the second tool, and a run whose guard did not run fails and goes to you ([CODEX.md](CODEX.md)).

**On this computer, by your recorded choice.** No container tool. The agents run with the reach of your account (your
files and sign-ins). You choose it with `python3 $KIT/scripts/factory.py choose where this-computer` (with a hyphen),
or by answering set-up's question, then type `this computer` (with a space) when asked; the settings change lands when
you approve it on the page. On a project not marked as real work, `choose` refuses ("Run set-up and answer real").
Both `choose` and doctor's line below work only once set-up has answered real and its settings pull request on GitHub
is merged and pulled. Then `factory doctor` prints `ok      real work: agents run on this computer, by your recorded
choice`, then its notes, in this order:

- "Agents run on this computer, with the reach of your account (your files and sign-ins)."
- "An agent here could also act as the runner's GitHub account, whose token is on this computer: it could write the
  runner's own notes on a card, such as attempt counts; it cannot approve or land work."
- Either "Your approvals are signed by the approval function, so an agent here cannot make one." or "Your approvals
  are not protected from the agents here: no signing key is set."
- Two sentences on the checks (the loop that tests and lands changes), one pair of three. With a separate checks
  machine: "The checks run on a separate machine, in a container: the token that lands work is not on this computer."
  and "The tests of a change run on that machine, behind its container wrapper." With your own container wrapper (the
  container command the tests run behind) here: "The checks run here, as you: the token that lands work is on this
  computer, so a test can read it." and "The tests of a change run behind your wrapper, which the kit has not
  proved." With neither: the same first sentence, and "The tests of a change run as you here and are not isolated
  from each other."

**In a container.** Each agent runs inside a container that holds no sign-in and no approval folder, and real work there
refuses to start an agent outside it. It needs a container tool on the computer (Docker or Podman) and an image with
Python 3, `git` and your two model tools. Set-up asks "practice or real" and checks the container works before it
finishes; `factory doctor` repeats the check. On a Mac that tool is Docker Desktop or Podman, and the project folder
must be somewhere the tool shares with the container (your home folder is); Podman may refuse the option that sets the container's user, which the kit
asks for, and set-up says so. A third GitHub account, one that only lands work, is for real mode and for checks that run
on a separate machine: it keeps your own sign-in off that machine. If you want the checks to run somewhere that is not
your computer, `docs/MACHINE.md` describes the small checks machine in your own cloud account (it has not been run in
a real account yet). Leave both for after this first hour.

### Things this guide takes for granted

- **A terminal and a Unix shell.** The commands are for macOS or Linux (on Windows, use WSL). On a Mac open
  Terminal (press Command and Space, type "Terminal", press Return); its shell is zsh and the commands here work in it.
  Paste only the command lines: if a line ever carries a note after a `#`, leave the note out, because zsh does not
  take notes on a command line. A variable you `export` lives only in that window, so each new window needs the exports
  again. On a Mac a new window is Command and N.
- **Install, once:** Python 3.9 or newer, `git` 2.31 or newer (2.38 or newer keeps an approval across a merge of
  `main`), the GitHub command line `gh` (cli.github.com; then run `gh auth login` and sign in as yourself), Claude Code
  and Codex (their install pages are in step 1). On a Mac, the first time you type `git --version` or
  `python3 --version` it offers to install Apple's Command Line Tools: accept; they bring `git` and a `python3` of 3.9.
  Homebrew is optional: `brew install gh` is one way to get `gh` (the download on cli.github.com is another), and
  `brew install git` replaces a `git` older than 2.38 (an older one cannot tell that a merge of main changed nothing,
  so reviews are asked again after every merge). `openssl` signs and checks your approvals and the demo needs it; macOS and most Linux
  systems already have it. `python3 --version`, `git --version`, `openssl version` and `gh auth status` should each
  answer.
- **The organisation and the repository.** On github.com, "+" then "New organization" makes a free organisation (GitHub
  offers "only the merge account may push to `main`" on organisation repositories only); then "+" then "New repository"
  inside it, tick "Add a README file", and keep it private. On a free organisation GitHub does not offer branch protection on a private repository. If the protect step of step 5 says that this private repository's GitHub plan does not offer branch protection, choose one: make the repository public (nothing real is in it), or move its organisation to a paid GitHub plan, then run the protect step again. Until then the factory merges nothing by itself, because it needs the protection for that: each change waits for you to merge it, and nothing on GitHub stops anyone merging or pushing to main without the factory's checks.
- **The agent accounts.** The builder is a separate GitHub account and needs its own e-mail address (in the three-account case so does the reviewing account). Invite each to the
  organisation (Organization, People, Invite member) and give it Write access on the practice repository (Settings,
  Collaborators and teams). GitHub does not let an account approve its own pull request, and the kit refuses to treat an
  agent account as you.
- **Their tokens.** Sign in as the builder account (and, in the three-account case, as the reviewing account in turn) and make a fine-grained personal access token (Settings,
  Developer settings, Personal access tokens, Fine-grained tokens): owner = the organisation, this one repository only,
  contents read and write, pull requests read and write, issues read and write, and an expiry of a week or less. An
  organisation may have to allow fine-grained tokens first (Organization settings, Personal access tokens); if the token
  page does not offer your organisation, that is why. The reviewing key is narrower than this: with two accounts, step 3 gives its permissions, and you make it under your own login. Keep the tokens where only you read them.
- **`gh auth status` must say you are logged in as yourself:** the runner uses your own login for what the kit reads and
  the page it writes, and your login is the account that lands work in this run. That is allowed in practice only: real mode refuses it
  (set-up and `doctor` say so), because the machine must never hold your sign-in. If it prints "Failed to log in to
  github.com using token (GH_TOKEN)" (or `GITHUB_TOKEN`), an old token is set in that terminal and overrides your
  sign-in: run `unset GH_TOKEN GITHUB_TOKEN` and check again.
- **The address of the kit**, in step 2's `git clone` line, is that of the kit's repository on GitHub, whose page you
  are reading. If you were given a copy of the kit some other way, clone that address instead.

## 1. Sign in to the two tools

Start each tool once by its name in a terminal (any folder), sign in when it asks, and leave it with its own exit
command:

```bash
claude
codex
```

You should see each tool start and accept your sign-in. If a tool is not found, install it from its own page:
Claude Code from [its install page](https://code.claude.com/docs/en/setup) and Codex from
[its repository](https://github.com/openai/codex) (both pages read on 27 November 2026).

**Notes: signing in.** `factory doctor` later sends one short test request to each tool, so it costs a few words of your
subscription, and says for each whether it is signed in and answered, started but did not answer (check the
network and the tool's sign-in), or is not installed. The kit never asks for or stores an API key: the tools use the subscription you signed in with, in practice mode and in real mode (a container then holds a copy of its own tool's sign-in; [README](../README.md#practice-mode-and-real-mode) says what that exposes). In real mode, for Claude Code run `claude setup-token` once and set `CLAUDE_CODE_OAUTH_TOKEN` where the runner runs: that long-lived token is what its agents use; without it they get a copy of the sign-in file, and `doctor` says which you have. An API key through the [relay](HOW-IT-WORKS.md#glossary) (the kit making the model calls itself) is an option for
real mode.

**On a Mac, practice mode needs the token too.** Claude Code keeps its sign-in in the Keychain on a Mac, not in a file,
so Claude Code can be signed in for you and still have nothing to give an agent, which runs in a folder of its own. The
check before set-up says so ("Claude Code is signed in for you", with what to do), and so do `factory doctor` and the page
when a card waits for it. Once, in your own terminal, run `claude setup-token`; then, in the terminal where the runner
runs, `export CLAUDE_CODE_OAUTH_TOKEN=<the token>` (type it there, never into a chat). An agent is given that token and
nothing else of your sign-in. Codex keeps its sign-in in `~/.codex/auth.json` unless it is set to keep it in the
Keychain: if the check says so, make the line `cli_auth_credentials_store = "file"` the one in `~/.codex/config.toml`
and run `codex login` again (a real run has not yet shown this).

## 2. Get the kit and the practice repository

In the folder where you keep projects:

```bash
git clone https://github.com/Monetiz3-com/kilburn.git kilburn
export KIT=$PWD/kilburn
gh repo clone your-org/practice
cd practice
```

You should be in the folder `practice`, which holds the README. If `gh repo clone` refuses, run `gh auth status`: it
must say you are logged in as yourself.

## 3. Give each account its token

In the terminal you will start the planning tool from (a new empty folder, not the practice project's), put the two tokens in place of the three dots; at this point only this terminal has these tokens:

```bash
export FACTORY_BUILDER_TOKEN=...
export FACTORY_REVIEWER_TOKEN=...
```

You should see nothing printed. The merge token is kept out of this terminal; step 5 sets it in the two loop terminals.
Nothing writes a token to a file; never type one into the chat. A token typed on an `export` line is kept in your
shell's history; to keep it out, type `read -rs FACTORY_BUILDER_TOKEN && export FACTORY_BUILDER_TOKEN` instead and
paste the token at the silent prompt (the same for each token).

**With two accounts, which this run uses.** `FACTORY_BUILDER_TOKEN` is made under account one, the extra account, for this repository only: Contents read and write, Pull requests read and write, Issues read and write, Metadata read. `FACTORY_REVIEWER_TOKEN` is made under your own login (account two) as a new fine-grained token for this repository only, with Contents read, Pull requests read and write, Issues read and Metadata read, and nothing else: it is not `gh auth token`, which has your login's full power and which the reviewing key must not have. Kilburn tries the reviewing key before any agent starts and stops with "the reviewing key can do more than review" if it is wider. The landing key is `FACTORY_MERGE_TOKEN`, set only in the two loop terminals of step 5 and never in this terminal; it must be a different token from the reviewing key (the kit refuses one token for both: "the landing key is also the reviewer key: make a key of its own for landing"). For this practice run `export FACTORY_MERGE_TOKEN=$(gh auth token)` is fine: it is your own login's token. The narrow alternative is a fine-grained token under your own login for this repository only, with Contents read and write, Pull requests read and write, Issues read and write, Commit statuses read and write, Administration read, Checks read, Actions read and Metadata read. Which permission each call needs is GitHub's word, and a real run has not yet shown it ([REAL-RUN.md](REAL-RUN.md)).

**Notes: the tokens.** The first is the builder account's token and the second the reviewer account's. Set them in the
terminal you start the planning tool from (set-up opens its pull request as the builder) and in each terminal of
step 7. The merge token can land work on `main`, so keep it out of the chat's terminal; steps 5 and 7 set it only in
the two loop terminals (`export FACTORY_MERGE_TOKEN=$(gh auth token)`). `gh auth token` prints your own login's token: your own login lands the work in this run.

## 4. Ask the chat to set up

Start the planning tool (`codex`) in a new empty folder (the one of step 3), and write, with the kit's folder and the
project's path spelled out (what `echo $KIT` prints, and where you cloned `practice`):

```text
Read /path/to/kilburn/skills/flow/setup.md and follow it to set up the factory for the project at /path/to/practice. The kit is release RELEASE.
```

Put the release you cloned in place of RELEASE: `git -C $KIT describe --tags --exact-match` prints it. The chat checks that release against the tag of the kit's folder; a copy built from a branch has no tag, and then you give the commit instead (`git -C $KIT rev-parse HEAD` prints it) and the chat checks that.

You should see it ask you the questions above, one at a time, then show a numbered list of what it found and will do
and wait for your yes. Answer **practice**. If it refuses, it leaves no file behind: tell it what it printed and it
asks again.

**Notes: what set-up asks and does.** The factory's skills are not installed yet (step 5 does that), which is why the
chat is pointed at the set-up skill by its path. It reads the repository itself (`your-org/practice`, with only a
README, is a new project). For this run: the two agents' logins (the builder and the reviewing account; the account that
lands work is your own GitHub login); the name you approve under: press Enter to take your own login (set-up refuses an agent account's name, and says why; with two accounts your own login is the reviewing account and the account that lands work, which is allowed); **practice**; one sentence about the practice project (it goes in its README). Everything else (the test
command, the format command, services, time limits, where the checks run, model names, how many cards at once,
the starter language) it takes from the repository or leaves at its default. Its list names the files it would
write and the files of the project's own it would change and why. What only whoever administers GitHub can do is
one list at the end, also written to a file beside the project, to forward as it is. Then it proves your tests can
catch a fault (it runs them, breaks the code on purpose in a scratch copy and runs them again), opens one pull
request with the settings, makes the labels and the page issue, writes the first page and tells you what is left,
one sentence each. It keeps your approval records in a folder beside the project
(`../.factory-records/<project>/approvals`), not inside it; do not delete it during the run.

If the project already has its own file at `docs/program/PRD.md`, set-up stops there first and shows the two marker
lines it would add to it, one after the other. It asks you, at your own terminal, under which heading they go (press
Enter for the end of the file) and then for one typed `yes`; the chat is told never to type it. It writes only those two lines
(a last line with no line end gets one, and it says so), keeps the file's line ends, and takes them back if a later
stage of set-up refuses. It refuses, and writes nothing, when the file is a link or has a second name, when only one of
the two markers is in it already, or when the heading you name is not there, is there twice, or is inside a fenced
block of code.

Set-up ends by printing the exact words for tomorrow's chat and keeping one hand-over file of a fixed name (`factory comeback` prints them again); Open a new chat in an empty folder and say what was printed: it names that file and the kit's owner skill by their full paths. In a new day the chat runs `git status` first and reads what changed under `docs/plan`; to go back to an earlier plan, restore the earlier version from the plan pull request history and ask for a new approval. When a wave is put for approval the chat says about how many model runs and a few hours it will use on your subscriptions: the kit cannot predict their usage, and this is not yet shown on a real run.

If the project's text is larger than the deploy scan reads, step 4 asks one more question, early: type `I have checked: nothing here goes live` if you have checked yourself (it is kept as your own check, marked "partly read"), or press Enter to keep "not sure".

## 5. Merge the settings pull request, then give the tools their skills

Open the settings pull request on GitHub, read it, merge it yourself, and tell the chat it is merged. It pulls `main`,
sets the branch protection and installs the skills into each tool. Then open a second terminal, the first of the two
loop terminals of step 7, and set it up: go to the folder `practice`, set the kit's folder, the two agent tokens and
the merge token (put each agent token in place of the three dots), and run `doctor`:

```bash
cd /path/to/practice
export KIT=/path/to/kilburn
export FACTORY_BUILDER_TOKEN=...
export FACTORY_REVIEWER_TOKEN=...
export FACTORY_MERGE_TOKEN=$(gh auth token)
export CLAUDE_CODE_OAUTH_TOKEN=...
python3 $KIT/scripts/factory.py doctor
```

On a Mac, `CLAUDE_CODE_OAUTH_TOKEN` is the token `claude setup-token` printed (step 1's note); elsewhere leave that line out.

You should see three plain sentences and no line that starts with PROBLEM, except the expected ones in
the notes under this step. A line that says a token is not set means that terminal lacks the exports of step 3.

**Notes: merging, the skills and `doctor`.** The chat never merges the settings pull request. It sets the branch
protection (`protect` shows what it would do first; `protect --apply` does it, the owners file by a pull request) and installs the skills (`install --tool claude-code`, `install --tool codex`): set-up
first, then install, so a project's own instruction file is left alone. **Where install puts things:** folders named
`factory-flow-...` (one for each skill of the kit, for each tool). For Codex they go to `~/.codex/skills`, which every project on this
computer reads. For Claude Code they go to `.claude/skills` in the project (to `~/.claude/skills`, also shared, for a
project that already has its own instruction file). A short map goes into `CLAUDE.md` and `AGENTS.md` of a new
project. None of this is committed or part of a pull request: the kit's skill folders
(`.claude/skills/factory-flow-*/`) are in the project's `.gitignore`, and `plan open` ignores the skills and the map.
A fresh clone of the project, or another computer, has neither the skills nor the map until `install` runs there.
There is no command that takes them out again; to do it, delete the folders whose names start with `factory-flow-`
from those skills folders, and the block between the `factory-kit` markers from the map files. From now on you can say
"set up" or "plan" without a path. Run `doctor` where the merge token is set, and tell the chat what it says: a
PROBLEM line is to be fixed or sent back. Its notes about practice mode and about landing under your own login are
expected, and so is the one PROBLEM about outside services having no secret command if you answered "-" to that
question: it stays until you have one.

## 6. Tell the chat what you want

Tell the chat, in your own words, one small thing: for example, "a function that greets someone by name". Keep the
wave to one task. You should see it ask questions in rounds, write the requirement, the Master PRD (the overall plan)
and one task in
`docs/plan`, and open one plan pull request with its card. Until then the status page shows "the plan is not written
yet". You approve that plan on the page in step 8.

Before it opens the plan pull request, the chat may stop and show you a list headed "Words and links to say yes to":
every word and link in the plan that looks like a name, such as a person, a company or an address. The list comes in groups (the project's own links, well-known public sites, file names, and
words that look like people or companies), the last shown name by name, and you type one yes for each group. The kit does not
know which of them are private; it only shows what looks like a name, so that you read the list. A name already in
the project's files on `main` is not asked again, and nor is one of the kit's own words standing alone (such as
"Plan"), so a first small plan may ask nothing; a plan with one new name will. If it asks, nothing is posted until you
type, at your own terminal, the line the chat gives you: `factory names --yes DIGEST`, where DIGEST is a short code the chat gives you. The kit shows the
names once more and waits for you to type `yes`. A yes to names is yours to give: the chat is told never to give it, and an
agent's run is refused. A name on your own private list is refused whatever you type; add the words you want kept out
with `factory precheck --private-names "Name, Other Name"`.

**Notes: the plan.** The requirement is what you want, the Master PRD the overall plan, a wave a group of cards, and
`docs/plan` the project's plan folder. The chat checks the plan before it opens it. When the plan lands, the
machine loop opens the card itself.

## 7. Start the two loops

Use the loop terminal of step 5, and open a third terminal set up the same way (the same five lines before `doctor`).
Start one loop in each:

```bash
python3 $KIT/scripts/factory.py run
```

```bash
python3 $KIT/scripts/factory.py machine --loop
```

You should see each write what it did. To see where every card stands, run `python3 $KIT/scripts/factory.py status`
in any terminal with those exports: one line per open card (its stage, pull request, checks, reviews and what it
waits for), then the agent slots in use. `machine --loop` ends with "machine: idle for N minutes, exiting" (N is `machine_idle_minutes`) only when nothing has happened for that long and no card is still being built, checked or reviewed. A card that waits only for you (your approval, an answer) does not keep it running, so start it again with the same command after you act; a long build or review does not stop it. keep the computer awake (see the notes below).

**Notes: the loops.** `run` starts the agents on cards and `machine --loop` tests and lands what you approved and
refreshes the page; the page is written by the machine loop, so start it before you look for the plan item. A Mac
that goes to sleep stops both loops: keep it awake while they run (System Settings, then the lock screen or battery
page, or run `caffeinate -d` in another window and leave it open). `python3 $KIT/scripts/factory.py status` prints
an `agents:` line that says how many cards the runner will work at once and what limits it; if it says none, stop
there and send that line back. The machine runs code from pull requests as you; for anything but a practice
repository, give it a container (set `FACTORY_GRADE_WRAPPER` to a container command prefix, see
`docs/SETTINGS.md`) or use real mode.

## 8. Approve on the page and watch one card land

Open the pinned issue called "Factory status page" on the repository's Issues tab (if it is not pinned, search the Issues for that title) and refresh it as the loops run. On a practice project the
page prints, beside each item that waits for you, one command (`approve-local`: it records your approval on this
computer); type it yourself, as it is, into the terminal where you set `KIT`, in the folder `practice`:

```bash
python3 $KIT/scripts/factory.py approve-local --item <the item> --version <its version> --value approve
```

The command then asks you to type the name of the item once more (the same name the page shows beside it): that is how it
knows a person is at the keyboard, and nothing is recorded until you have typed it.

You should see the card land: the page shows it done and the commit on `main` ends with the card's `Task:` line. If
no item appears, check that the machine loop is running: it writes the page.

**Notes: the page.** The page is the issue named `page_issue` in the settings (set-up made it and pinned it). You will see
the card go through the spec (what the card must do, written, checked, reviewed, landed), the build (made, tested,
checked), and then wait for you. Its first lines say what is stopped and why, then what waits for you, then the
cards, each with a word for where it stands. Do not ask the chat to run the approval line (see "The assistant you
chat with acts as you"). Run it from the project folder; the item and the version are the two words the page
prints after `--item` and `--version`.

### A second tiny wave, then the report

Once the first card has landed, ask the planning chat for a second tiny wave on the same practice repository: one more
trivial task, planned, approved and landed the same way. The run is two waves, not one, so that the report can be told
the waves apart; the second wave adds time to the hour, and we have not measured how much. Then run
`python3 $KIT/scripts/factory.py report --wave 1` and the same with `--wave 2`, and keep both outputs. The second
wave's file also needs `limits` and a `measure`, or the plan check refuses it: `limits` holds the whole numbers
`new_files` and `new_packages` (whole numbers, none allowed), and `measure` holds a `name`, the `command` that prints a number
(for example the count of the repository's tests) and a `target`. Ask the chat to write them, so that the report shows
a number before and after. Write down the minutes you spent yourself on each wave and each step
where you had to recover something: the kit counts the agents' minutes, not yours. [The real-run list](REAL-RUN.md) says,
in its last items, what each report should show and what you would see if it is wrong.

## 9. How to stop everything

Press Ctrl-C in each of the two terminals. You should see the runner say in one line how many agents it stopped; a
second Ctrl-C does not wait. Nothing starts again until you run the loops again, and they pick up from what GitHub
shows. If a safety block halted the team, the page offers "Start again" (or run
`python3 $KIT/scripts/factory.py resume`). To end the run, see the notes below.

**Notes: stopping and ending the run.** The runner stops every agent it started (each by its process group, and in real
mode its container by name). A card is not charged an attempt for a run the stop ended. The loops pick up from
GitHub because the factory keeps its state there and not in a file on your computer. To end the practice run:
close the open cards and pull requests on GitHub, delete the two tokens (each agent account's Settings, Developer
settings, Personal access tokens, Delete; check by running `GH_TOKEN=<token> gh auth status` with a token you kept
in a private note: it must say the token is invalid), and delete the practice repository. Your own login's token
is the one `gh` holds; leave it.

## If something goes wrong

- A **parked** card needs a person; the page says why in one sentence. Tell the chat, or send the sentence back.
- A **refusal** from `run`, `machine` or the chat is the kit declining on purpose and saying why, not a crash. Ask
  the chat to run `doctor`, then send both outputs back.
- `machine --loop` ending with "machine: idle for N minutes, exiting" is not a fault: nothing had happened for that long and no card was in the build, the checks or a review. Start it again after you have acted.
- Stuck for more than a few minutes on a step? Stop there and send back what you have: that is what this run is for.

### What to send back

The findings of this run become the kit's next tasks, so send back what you saw, in this order, to whoever is helping you
with the first run, pasted into the chat you are using with them. Copy it as text, whole (for the page, open the issue's
edit view and copy the raw text):

1. The output of `python3 $KIT/scripts/factory.py doctor`, from step 5, and again at the end.
2. The status page as it stood at the end of step 8 (the text of the page issue), and once earlier, when a card first
   waited for you.
3. Every refusal line you met, from any command or from the page, with the step you were on.
4. For each item of [the real-run list](REAL-RUN.md) that you could check, one line: what
   you saw, and whether it matched what the list says you would see if it were wrong.
5. How long each step took, as a rough figure, and where you waited.
6. The two reports, `report --wave 1` and `report --wave 2`, and the minutes you wrote down for each wave.

**No secrets.** Never send a token, the contents of a sign-in file, or any file from your home folder. The three outputs
above never hold one: `doctor` names a variable (`FACTORY_BUILDER_TOKEN is not set`), never its value; the page is
scanned for secrets, paths, hosts and addresses before it is written and a line that matches is withheld; a refusal line
is written in words about the situation, with no value in it. Do not send the factory's run records or an agent's log:
they hold what the models read and wrote. If you are not sure that a line is clean, leave it out and say what it was
about.

## Next

- [The practice guide](PRACTICE.md) is the step before any real project: one practice card and a recovery exercise, and `factory practice` writes down what it showed.
- [What only a real run can show](REAL-RUN.md) lists what a first run checks, with what you would see if it is wrong.
- [The quick start](QUICKSTART.md) runs the same commands by hand, on your own project.
- [Bringing an existing project](EXISTING-PROJECTS.md) covers a project that already has checks and open pull requests.

### The same commands, by hand

The chat runs these for you. Run them yourself if you prefer, each in the project's folder; set-up asks one question at
a time with a default and what the answer means. Enter takes the default, except at "Write it": its default is no,
so Enter writes nothing, and you type yes when you are ready. Some answers are your own words and are typed by you at
the terminal: where the agents run, the mode, each yes to write or publish, the deploy answer, the choices about old
instruction files and "go on" after a failed computer check. An answers file or a pipe is refused for them, and a chat
with no terminal hands you the line to type. [THREAT_MODEL.md](../THREAT_MODEL.md) says who is typing.

```bash
python3 $KIT/scripts/factory.py setup
```

Then, after you merge the settings pull request:

```bash
git pull
python3 $KIT/scripts/factory.py protect
python3 $KIT/scripts/factory.py protect --apply
python3 $KIT/scripts/factory.py install --tool claude-code
python3 $KIT/scripts/factory.py install --tool codex
python3 $KIT/scripts/factory.py doctor
```

And after the plan is written (the planning tool writes it with you):

```bash
python3 $KIT/scripts/factory.py plan check
python3 $KIT/scripts/factory.py plan open
```

The machine loop opens the card once the plan lands; `python3 $KIT/scripts/factory.py queue` does the same at once.

Three words in the questions need a gloss: "starter language" is the language of the small starter project; "test
command" is the command that runs your tests (`-` means none); and in "where the checks run", `practice` there is a place,
not the practice mode above, so take the default. Set-up answers the other settings (outside services, risky paths, the format command, the test command and the like) from what it finds in the project, says them in its summary, and asks about one only when it finds nothing usable or when you name its line in the numbered list. Set-up first, then install: install leaves a project's own instruction file alone unless the
project said otherwise. `plan check` refuses a plan that is unfinished or has an open question and says which line.
