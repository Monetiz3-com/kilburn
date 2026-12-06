# Quick start

> **Kilburn**: From functional spec to finished software.

This page gets you the whole flow watched on your computer, then Kilburn set up on a project of your own. It is for
anyone about to try Kilburn for the first time.

## Before you start

Watching the flow, the first two steps, needs Python 3.9 or newer, `git` and `openssl`. It costs nothing and needs no model
account, no GitHub account and no network.

The steps after them, on your own project, also need:

- a repository on GitHub and a copy of it on your computer;
- the GitHub command line `gh`, signed in as you (`gh auth status` says so);
- two model tools signed in: Claude Code from [its install page](https://code.claude.com/docs/en/setup) and
  Codex from [its repository](https://github.com/openai/codex) (both read on 27 November 2026);
- two GitHub accounts for the agents, each with its own e-mail address and a token;
- for the practice run [the first hour](FIRST_HOUR.md) walks, a GitHub organisation you administer (a free one is enough).

Where the agents run is a choice of three, and [the README](../README.md#what-you-need) says what each needs: *practice
mode*, the default, runs them as you on this computer; *real work on this computer*, by your recorded choice (a settings
change you approve), gives them the reach of your account and needs no container tool; *real work in a container*
(Docker or Podman, an image you build yourself) seals them off from your other files, the network and your passwords.
Start in practice mode, on a practice repository.

Words used here. `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder;
`$KIT` is the folder the kit was cloned into (step 1 sets it). A *card* is one piece of work, kept as a GitHub issue. The
*status page* is the pinned issue where you approve. Every other word is in [the glossary](HOW-IT-WORKS.md#glossary).

## 1. Get the kit

In any folder where you keep projects:

```bash
git clone https://github.com/Monetiz3-com/kilburn.git kilburn
export KIT=$PWD/kilburn
cd kilburn
```

The address is that of the kit's repository on GitHub; if you were given a copy of the kit some other way, clone that
address instead. You should see a folder `kilburn`, and be inside it. `KIT` is the kit's folder; the steps
for your own project use it, and a new terminal needs the `export` line again.

Before the steps for your own project, check the computer: `python3 scripts/factory.py precheck` says for git, `gh` and each model tool whether it is missing, signed out or cut off by the network, and what to do about each. [The first hour](FIRST_HOUR.md#read-this-out-first-what-you-need-how-long-and-the-fewest-accounts) says what you need, how long it takes and the fewest accounts the kit accepts.

## 2. Run the demo

In the folder `kilburn`, in an ordinary terminal:

```bash
python3 scripts/factory.py demo
```

You should see each step print as it finishes, over about five minutes, up to about eight on a busy machine (measured on four-core Linux machines in November 2026; yours will differ), ending with "every step is done". The demo runs the
kit's real code against an in-memory GitHub and scripted stand-ins for the models: a new project, a half-built one and a
mature one with a JVM build. The same walk is the kit's own test (`tests/test_end_to_end.py`).

The steps after the demo are for your own project. Do them first on a practice repository: [the first hour](FIRST_HOUR.md) walks
them one at a time, with the planning tool running these same commands for you. `$KIT` is the kit's folder as step 1 set
it (in a new terminal: `export KIT=/path/to/kilburn`), and every command runs in the folder of your
project's copy unless a step says otherwise.

## 3. Run set-up

In your project's folder:

```bash
python3 $KIT/scripts/factory.py setup
```

You should see it find the repository from your copy's GitHub address (a git remote named `origin`), find most other
answers in your files, and ask only what an owner can answer: the GitHub names of the two agent accounts (no default:
type them), the name you approve under (no spaces; several names are separated by commas), practice or real ("Is this a
practice project or real work? … Answer practice or real"), and, for a new project whose README does not yet say what it
is for, one sentence. It asks at the keyboard, and it never asks for a password or a key. Answer *practice*.

For real work it asks two more things. Where agents run: it shows what running them on this computer means and asks you
to type `this computer` (`this-computer` and capitals are taken too), or press Enter to set up a container instead; on
Enter it says "Nothing is recorded for this computer. Real work then needs a container, which holds a copy of the tool's
sign-in and nothing else of yours; until one is set up, no agent starts." And "The account or app that lands work": type
the login of a third account that only lands work (real work refuses your own login there; with two accounts, see [TWO-ACCOUNTS.md](TWO-ACCOUNTS.md)).

## 4. Let it prove your tests

Set-up runs your tests (the *test command*: the command that runs them), then breaks your code on purpose in a scratch
copy and runs them again. You should see that the tests caught the fault. When it cannot find how your tests run, it asks
"What command runs them?" (an engineer knows it; for example `make test`).

## 5. Merge the settings pull request

Set-up opens one pull request with the settings and prints the steps left, one sentence each (tokens to set, an
administrator to ask). You should see the pull request on GitHub. Read it, merge it yourself, then run `git pull` in your
project's folder. Then protect `main`, so that the checks must pass and the last push must be approved by another
account. First look at what it would do (this changes nothing, and says what is already on `main`):

```bash
python3 $KIT/scripts/factory.py protect
```

When that is what you want, set it. `--apply` puts the owners file on a pull request (never on `main` itself) and sets
the protection; if `main` is already protected it stops and says what would change, and `--replace-existing` keeps everything
your protection has: the factory only adds or raises, and says what:

```bash
python3 $KIT/scripts/factory.py protect --apply
```

## 6. Check the set-up

In your project's folder:

```bash
python3 $KIT/scripts/factory.py doctor
```

You should see that nothing is wrong. If something is, it says what and what to do, in three plain sentences.

## 7. Give each model tool its skills

In your project's folder ([what install writes, and where](INSTALL.md)):

```bash
python3 $KIT/scripts/factory.py install --tool claude-code
python3 $KIT/scripts/factory.py install --tool codex
```

You should see a line such as `install claude-code: … written, … kept`. Set-up comes first, then install: your own
instruction file is not changed. A file it leaves alone is named with the reason.

## 8. Tell the planning model what you want

Start the planning tool (Codex, by default) in a new empty folder, give it your project's path, and say it in your own words. The agents the runner
starts later are set-up's: Claude Code writes and builds, Codex reviews. It writes the requirement, the *Master PRD* (the
overall plan) and the first *wave* (a group of cards) as a pull request, and asks you to approve that exact version on
the status page. You should see, until you do, "the plan is not written yet" as the item waiting for you.

## 9. Start the two loops

Each in its own terminal, both in your project's folder. Each terminal needs `KIT` and the tokens set-up named in step 5:
for a practice run, `FACTORY_BUILDER_TOKEN` and `FACTORY_REVIEWER_TOKEN` (the two agent accounts' tokens) and
`export FACTORY_MERGE_TOKEN=$(gh auth token)` (your own login lands the work in a practice run; [the first
hour](FIRST_HOUR.md), step 5, shows the lines):

```bash
python3 $KIT/scripts/factory.py run
```

```bash
python3 $KIT/scripts/factory.py machine --loop
```

You should see the first (the runner) start agents on cards, and the second (the checks machine) test, land what you
approved and refresh the page. The second stops by itself after `machine_idle_minutes` (15) quiet minutes, a setting;
start it again with the same command. Ctrl-C in the first terminal stops every agent. `factory status` in a third
terminal shows where every card stands.

## 10. Approve on the status page

You should see each item waiting for you. In practice mode the page has no buttons: beside each item it says "There are
no buttons here" and prints the one `approve-local` command for you to type in a terminal in your project's folder (a chat never runs it for you; it asks you to type the item's name). Buttons
come only with the cloud approval function ([the checks machine](MACHINE.md)). A *parked* card (one that needs a person)
offers its choices; pick one.

## If something goes wrong

- **`git` is not found** (step 1): install it first.
- **The demo says it needs `openssl`** (step 2): install it (macOS and most Linux systems have it). If a step is not done,
  the demo names it and stops with an error: that is a fault in the kit; report it with the line it printed.
- **A Kilburn command fails inside a model tool's command runner**: run the demo, set-up, install, doctor and the runner
  in an ordinary terminal. Inside a sandboxed runner, git may be refused the folders Kilburn needs (seen once on a Mac
  with a tool's sandbox on; [REAL-RUN.md](REAL-RUN.md), item 50).
- **`gh auth status` says it failed with a token from `GH_TOKEN` or `GITHUB_TOKEN`**: run `unset GH_TOKEN GITHUB_TOKEN`.
- **Set-up says "You are not signed in to GitHub on this computer …"** (step 3), or GitHub has no repository this account
  can write to: it offers to carry on just to see what it would do, keeping nothing. Answer `n`, fix it, run set-up again.
  Answering `y` is a look only: it ends "nothing written (a look only: fix what was said at the start, then run set-up
  again in this folder)". Without a GitHub account and repository, a trial is the demo and set-up's preview: answer `y`,
  and if it asks for the repository, type any owner/name, such as `acme/widgets`.
- **Set-up stops** (step 3): without a git remote named `origin` the repository is the first question, with no default, and
  three empty answers stop it (the three yes-or-no questions of the first hour, about the repository, whether anything goes live and whether a command can reach a cloud, ask again on an empty Enter). Run without a keyboard (from a script, or with its input closed) it stops with "setup: input ended before … was answered". For the where-agents-run question, any answer other than the words is asked again ("type exactly: this computer, or press Enter to skip"); when the tries run out it stops with "setup: no usable answer to …" and writes nothing. A refused set-up keeps only its log of what GitHub answered, when GitHub refused: "Nothing was
  kept: your settings and files are as they were before set-up. Only .factory/runs/github-errors.log stays: it holds what
  GitHub answered, which explains the problem."
- **The tests are not proven** (step 4): set-up says which of four things happened (too slow, services did not start,
  command not found, tests failed), leaves no file behind, and you can run it again.
- **`doctor` says "There are no settings in this folder yet"** (step 6): no set-up has finished here, or its pull request
  is not merged and pulled yet.

## Next

- A project that already exists (its own checks, merge queue, open pull requests) starts in *observe mode*: its own process
  keeps landing work and Kilburn lands nothing of the project's. [Bringing an existing project](EXISTING-PROJECTS.md)
  covers `factory adopt` and the cut-over that ends it.
- What only a real run can show: [REAL-RUN.md](REAL-RUN.md).
- [How it works](HOW-IT-WORKS.md) explains each step, [the runner](RUNNER.md) what moves a card, and
  [SETTINGS](SETTINGS.md) every setting.
