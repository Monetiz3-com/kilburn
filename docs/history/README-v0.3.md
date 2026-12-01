# Software Factory Kit

This is a record of 26 November 2026: the README of the kit's version 0.3, before it was named Kilburn. It is kept as written and is not the current design; what is true now is in the [PRD](../program/PRD.md).

A small runner that turns GitHub issues into merged pull requests using AI coding agents, with GitHub as the only
source of truth and a person always making the final merge.

You label an issue `factory`. The runner writes a spec, has a builder model implement it on a branch, waits for the
checks, has a *different* model review the exact commit, and then stops and asks a person to merge. Every step is
judged from what GitHub shows (which account opened the PR, which checks passed on which commit, which account
approved which commit), never from what an agent says about its own work.

```
 issue labelled `factory`
   intake ─► spec ─► build ─► gate ─► review ─► human ─► done
             │        │        │        │         │
   secondary model    │   checks on the │   a person merges
   writes the spec    │   exact head    │   (the runner never does)
            secondary model      primary model reviews
            builds, opens PR     the exact head commit
```

> **Status:** v0.3 runs today as described here. v0.4 (a shared coordination store, a merge job as the authority, and
> three safety layers) is the design target in [docs/DESIGN.md](../../docs/DESIGN.md), built task by task.

## Runs on free GitHub

**A merge queue for GitHub Free public organization repositories and GitHub Team private repositories, where
GitHub's own merge queue on a private repository needs Enterprise Cloud.** The merge job grades each pull request against the current `main` and
lands one at a time, so `main` stays green without GitHub Enterprise, Mergify or Graphite.

| You have | What works |
|---|---|
| GitHub Free, public repository | Everything. Job mode (the merge job merges) needs the repository to belong to an organization, which can be a free one: only organization repositories can restrict who pushes to `main`. |
| GitHub Free, private repository | Not enough: GitHub protects branches of private repositories only on paid plans. |
| GitHub Team (or Pro for a personal repository), private repository | Everything; job mode needs an organization, so Team. |
| GitHub Actions | Optional. The runner and the merge job can run on your own machine and use no Actions minutes. Hosted grading (`merge-job --hosted`) uses minutes from your plan's included allowance: a grading run when a pull request is opened, reopened, edited or gets a new head, and a merge run after each grading run, every 15 minutes and by hand. |

Plans and limits are GitHub's: see [protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
and [merge queues](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue).
Why each rule is there, with its public source: [docs/WHY_IT_WORKS.md](../../docs/WHY_IT_WORKS.md).

## The problem

One coding agent can be watched by one person. Ten or a hundred cannot. They fight over the same task, mark their
own work done, review each other on what they say rather than what they did, and each one holds credentials that
could reach far beyond its task. Public experience with large agent teams (up to a thousand agents on one problem)
shows two things: agents coordinate well through nothing more than git and a shared database, and safety holds only
when containment, real-time checks and offline review grow with the team. This kit gives a project those pieces:
pull-based tasks, grading by checks the agent cannot edit, review by a separate account on the exact commit, and
layered controls around the agents.

## How it fits together

```
  owner ── files issues, merges (or lets the merge job merge once protection is on)
    │
  GitHub issues ──► runner ──► agent worktrees (builder / reviewer, one account each)
                      │              │
                      │              └─ push task/<id> only ───► pull request
                      │                                              │
                      ├─ reads GitHub again after every run ◄───── checks + review on the exact head
                      │                                              │
                      └─ v0.4: coordination store ─ tasks, notes,    └─► main (protected)
                         announce, assign, landed, run records
```

The arrows are the only paths. An agent never writes main, never merges, and never sees another role's token: its
environment is built from an allowlist (`agent_env` adds names, never a token), and the project's tests run PR code
with no token or model key.

## Safety: three layers

No single layer is enough, so the kit plans three (details and task ids in
[docs/DESIGN.md](../../docs/DESIGN.md#safety-model-three-layers)):

1. **Containment.** Built today: agents push only `task/<id>`; each agent holds only its own token; PR code under
   test sees no token; a card whose title or body was written or edited by an account without write access goes to
   a person before any agent reads it; `protect` sets branch protection (checks and an
   approval of the last push); privacy and secret scan of every change. Planned: a sandbox per agent with no network
   except a relay, tokens kept outside the agent, a store role that cannot change the schema.
2. **Real time.** Built for Claude Code agents: every tool call goes through a deterministic pre-tool hook
   (`scripts/hooks/pretool`, passed with `--settings` at launch, so nothing in the worktree can remove it) and then
   an action classifier (built-in rules, or your `classifier_cmd`, which sees the action only; an error, timeout or
   unreadable answer blocks). The hook refuses pushes to main, force pushes, merges, approvals by a non-reviewer,
   writes to `refs/notes/factory`, reading tokens, `.env` or credential files, pushes to any branch but the agent's
   own `task/<id>`, writes outside the agent's worktree or the task manifest's `paths` (read from main at launch),
   acceptance tests in a behaviour task, and edits of `.factory/`, `.github/`, `.claude/`, `.git/` or the kit.
   Three blocks in one run (an unreadable call or a hook fault counts) end the turn and park the card with a
   person; a security-class block
   (a deterministic rule other than a path or acceptance scope block) writes the halt marker `.factory/halt`, after
   which every agent's next call is refused, the runner starts no agent and `claim` refuses until an owner runs
   `factory resume`. A classifier verdict blocks and counts but does not halt. To start by watching, set
   `hook_mode: observe`: every call runs and each one the hook would have blocked is recorded in the run's events
   (and flagged by `review-run`); `hook_rules` keeps chosen rules at `halt` or `block` meanwhile. Not
   enforced: Codex and other runtimes get no per-call hook; shell commands are parsed
   for the files they write on a best-effort basis (a script or one-liner can hide a write, which the sandbox and
   the merge job's path check must catch).
3. **Offline.** Built: after every agent run the runner moves its hook decisions and transcript into append-only,
   hash-chained run records (`.factory/records/` or `records_dir`; `factory records verify` catches an edited,
   deleted, reordered or cut-off entry; set `FACTORY_RECORDS_KEY` in the runner's environment to make the chain an
   HMAC). A monitor reads transcripts, store notes and PR bodies for instructions to reviewers, attempts to disable
   checks, prompt injection, exfiltration hints and sabotage (rules, plus your `monitor_cmd`; a failing command is
   itself a flag) and posts flags to `alert_issue`. `factory review-run <id>` replays a whole run, across agents,
   through the current hook, classifier and monitor and flags near misses and work split into harmless halves.
   Not enforced: without a sandbox the records folder is protected only by the hook, not by the operating system.

[`THREAT_MODEL.md`](../../THREAT_MODEL.md) maps each threat to the controls above and to red-team scenarios that CI runs
on every push (FK-413); a scenario that is no longer caught fails the build.

**By default the kit is not an isolation boundary** (`doctor` says `isolation: none`): agents run as your user, with
network access, in a git worktree. Set `sandbox.runtime` to `docker` or `podman` and each agent runs in the
reference container instead: an unprivileged user, no network except the relay (model calls and HTTPS to
`sandbox.network_allow`), only a copy of its own worktree mounted, and CPU, memory, process and disk limits. Without
it, run the kit on a machine you are willing to give an agent, with tokens scoped to the one repository.

## Why it is built this way

- **No self-approval.** The builder and the reviewer are separate GitHub accounts, run by different model families by
  default. A review only counts when GitHub shows it came from the reviewer account, on the current head commit.
- **Evidence, not narrative.** The reviewer's prompt holds the diff, the spec, the tests and the checks, read by the
  runner; never the PR title, body, comments or commit messages, and the hook refuses its reads of them (FK-414).
- **Evidence, not claims.** After every agent run the runner reads GitHub again. If nothing changed, the run counts
  as a failure, whatever the agent printed.
- **Evidence anyone can open.** Evidence is a file in the repository at a commit, or a check or review on GitHub.
  The merge job and the runner refuse a PR body that cites a file on one machine (a home, temporary or `~/` path, or
  a `file://` link), and the scan fails a change that adds one to a prose file. No receipts, hashes or provenance
  files: the head's commits and checks are the record.
- **Bounded loops.** Three attempts on a side (spec or build), or three review rounds without approval, and the card
  goes to a person with one comment saying why. A push or a stage change never resets the count;
  `factory release-card` allows more.
- **A person merges.** `factory.py protect` sets branch protection so a merge needs passing checks and an approving
  review of the last push; the runner has no merge step at all, and a merge by an agent account is flagged.
- **Small.** About 1,300 lines of standard-library Python. No service to host and, in v0.3, no database: state lives
  on GitHub. (v0.4 adds an SQLite file by default, Postgres for several machines: set `FACTORY_DATABASE_URL`, `pip install
  psycopg`, run `factory db init` once as the owner.)

## Quick start

To watch the whole loop first, with a scripted agent and no model account, follow
[docs/QUICKSTART.md](../../docs/QUICKSTART.md): the example project in `examples/hello` goes from an issue to `main`; the
walkthrough aims at ten minutes, but that is a target, not a measurement. What has been timed so far: the kit's own end-to-end test runs that example from issue to
landed (spec, review, build, review, two merges by the merge job, issue closed) against a local git remote, with the
scripted agent and no network, in about 5 seconds on a laptop. The minutes a newcomer spends on accounts, tokens
and a real GitHub repository have not been timed yet. The steps below set the factory up on your own project.

You need Python 3.9+, `git`, the [GitHub CLI](https://cli.github.com/) (`gh`), and two agent CLIs that accept a
prompt on standard input, for example [Claude Code](https://docs.claude.com/en/docs/claude-code) (`claude -p`) and
[Codex](https://github.com/openai/codex) (`codex exec -`). [gitleaks](https://github.com/gitleaks/gitleaks) is
recommended for secret scanning.

1. **Make two GitHub accounts** (machine users) for the agents, for example `acme-builder` and `acme-reviewer`, and
   give both write access to the repository. Create a fine-grained token for each and export them:

   ```bash
   export FACTORY_BUILDER_TOKEN=...   # acts as acme-builder
   export FACTORY_REVIEWER_TOKEN=...  # acts as acme-reviewer
   ```

2. **Install** from the root of your project (a clone of the GitHub repository):

   ```bash
   python3 /path/to/software-factory-kit/scripts/factory.py init --apply --labels
   ```

   This writes `.factory/config.json`, an issue template and ignore lines, and creates the labels.

3. **Answer the setup questions**:

   ```bash
   python3 /path/to/software-factory-kit/scripts/factory.py setup
   ```

   It asks, with a default for each: the repository; which model builds and which reviews (Claude or GPT) and the
   command for each; the builder, reviewer and optional second reviewer logins; whether those logins go in the
   committed config or stay on this machine (`FACTORY_BUILDER_LOGIN`, `FACTORY_REVIEWER_LOGIN`,
   `FACTORY_REVIEWER2_LOGIN`); how many cards are worked on at once; when a spec needs approval; owners; and the
   test command. It shows the file, writes it on a yes, says which token variables are set (never their values) and
   runs `doctor`. `setup --answers answers.json` takes the same answers from a file. You can also edit
   `.factory/config.json` by hand (see [Configuration](#configuration)).

4. **Check and protect**:

   ```bash
   python3 /path/to/software-factory-kit/scripts/factory.py doctor
   python3 /path/to/software-factory-kit/scripts/factory.py protect --apply
   ```

   `doctor` proves each token logs in as the account the config names and that both model commands run.

5. **File an issue** with the "Factory card" template (a Goal and Acceptance items), then run:

   ```bash
   python3 /path/to/software-factory-kit/scripts/factory.py run
   ```

   Use `run --once` for a single pass and `status` to see every card, its PR, checks, reviews and what it waits for.

   A card opened or edited by someone without write access stops at `stage/human` before any agent reads it. Read
   the text; if it is safe, comment `FACTORY TRUST` (first line) and remove the `stage/human` label.

## Merge train: a merge queue on free GitHub

GitHub's merge queue needs Enterprise Cloud for private repositories. The kit's merge train needs no paid service. It runs on GitHub Free or Team with free Actions minutes and no branch protection.

```
factory.py init --apply --train [--ci-workflow ci.yml]
```

This writes `.factory/train.py` (one standard-library file, so the repository runs it without the kit) and `.github/workflows/factory-train.yml`. Your CI workflow needs a `workflow_call` trigger with a string input `ref`, and it checks out `${{ inputs.ref || '' }}`.

1. A PR joins the train with the label `queue`, after its review PASSes on the current head. The head must be named by a `graded-sha:<sha>` label (at least 7 characters), or by a comment whose first line is a `factory-verdict … PASS` and that contains the full head SHA. If the head changed since the grade, the label comes off, with a comment.
2. Every 10 minutes, or by hand (`factory-train` workflow, Run workflow), the train branches `train/<run>` from main. It merges the queued PRs (oldest label first, at most `max`) with `--no-ff` and runs your full CI once on the result. One CI run covers the whole batch.
3. If CI is green, main is fast-forwarded to the train head with a plain push, never forced. GitHub marks the PRs merged, and each gets the main SHA and the run link.
4. If CI is red, a train of one blames its PR (`train-failed`). A bigger train holds back its second half (`train-hold`), so the next train carries only the first half. The bisect state lives in labels, so nothing is lost if runs overlap.
5. If a PR conflicts, it gets `train-conflict` and a comment, and the PRs behind it still go. If main moved during the run, nothing lands and the PRs stay queued.

Settings, under `"train"` in `.factory/config.json`:

| Key | Default | Meaning |
|---|---|---|
| `max` | `5` | PRs per train |
| `serial_paths` | `[]` | Path prefixes (for example migrations): at most one PR touching them per train |
| `refuse_paths` | `[".github/workflows/"]` | PRs touching these are turned away. The Actions token cannot push workflow changes, so land those by hand |
| `squash_marks` | `[]` | Commits whose presence in a PR's history makes the train squash it. The PR is then closed, not marked merged |
| `label`, `conflict_label`, `failed_label`, `hold_label`, `graded_prefix` | `queue`, `train-conflict`, `train-failed`, `train-hold`, `graded-sha:` | Names |

Once the train is live, nobody merges main into a branch to land it, nobody grades a merge-up, and nobody posts about landing: the train decides the order.

## CI tests on main's tip

On a pull request GitHub runs CI on `refs/pull/N/merge`, a merge it builds in the background. That merge can sit on a main many merges old. The run then tests code main no longer has, and a check that reads live main (a ratchet, a baseline) shows a red the PR did not cause. Pushing again only to refresh CI changes the head and voids its reviews. Re-running the run does not help either: it checks out the same stale merge.

`factory init` writes `.factory/ci_base.py`. Make the two steps in `templates/ci-base-steps.yml` (removed in wave 15) the start of every job in your pull-request CI workflow: a checkout with `fetch-depth: 0`, then `python3 -I .factory/ci_base.py` with `GITHUB_TOKEN: ${{ github.token }}` in the step's environment. The token is read-only and reaches only this step's fetches; it is never written to the repository. On a pull-request run the step refreshes main from the remote. It then makes sure HEAD is a merge of exactly the event's PR head into that fresh tip. A checkout already in that state is kept. Any other checkout is rebuilt from those two commits in the same run: a merge built on an old or divergent main, a merge of another commit, or the head alone. Every later step then tests what would land. The log says `HEAD is now at <merge>, a merge of <head> into <main tip>`, and `FACTORY_CI_MAIN` holds that tip. The step fails rather than passing unchecked when a pull-request run has no readable event file, when main cannot be refreshed (a cached `origin/main` is not proof of the tip, so the base is reported unverified), when a shallow checkout cannot be deepened, when the PR head is missing, or when the checkout has uncommitted changes. A conflict with main also fails, and says to merge main in; that red is real. A PR head already in main tests main's tip itself. A `pull_request_target` run is refused: its checkout has write access, and merging PR code into it would hand that code the access. A push or `workflow_call` run (the merge train's) is left alone. The kit's own CI runs the same step in every job.

## Configuration

`.factory/config.json` (anything left out takes the default):

| Key | Default | Meaning |
|---|---|---|
| `repo` | from `origin` | `owner/name` |
| `accounts.builder` / `reviewer` / `reviewer2` | – | GitHub logins the roles act as. All different. `reviewer2` is needed only for risk-labelled cards. |
| `tokens.*` | `FACTORY_*_TOKEN` | Names of the environment variables holding each account's token. `tokens.runner` empty = your own `gh` login. |
| `models.secondary` | Claude Code | Writes specs and builds. `{"family": "claude", "command": ["claude", "-p", "--output-format", "json"]}` |
| `models.primary` | Codex | Approves specs and reviews code. `{"family": "gpt", "command": ["codex", "exec", "-"]}` |
| `models.<side>.runtime`, `prompt` | from the command's name | The runtime adapter: `claude-code`, `codex`, or `command` for any other CLI, which takes the prompt on `stdin`, as an `arg` (a `{prompt}` item) or in a `file` (a `{prompt_file}` item). See [docs/CODEX.md](../../docs/CODEX.md) for what each runtime enforces. |
| `profile` | `""` | `cross-family` enforces two model families (no family approves its own work) and `spec_review: always`, over any hand-set value. Empty: one family is fine. |
| `require_two_families` | `false` | The reviewing model must be a different family from the building one, without the rest of the profile. Separate accounts are required either way. |
| `spec_review` | `risk` | When the primary model must approve the spec PR: `always`, `risk` (risk-labelled cards only) or `never`. In `merge_mode: job` it always applies (protection needs one approval on every PR). |
| `risk_labels` | `risk/security`, `risk/database`, `risk/access`, `risk/ci`, `risk/spend` | Cards with one of these need `reviewer2` too, for the spec and the code. |
| `required_checks` | `[]` | Check names that must pass on the head, on top of the runner's own gates (`factory/scan` and `factory/test`), which are always required. Empty: every counted check present must pass. |
| `status_creators` | `[]` | CI accounts whose commit statuses count. Statuses from any other account are ignored, and `factory/scan` and `factory/test` count only when the runner posted them (never from CI or a check run). Check runs from CI apps always count. When several sources report the same check name, the worst result wins. **Upgrading:** if your CI posts commit statuses (not check runs), list its account here, or its failures stop counting; `factory doctor` warns about every status creator it ignores on main. |
| `test_cmd` | `""` | Optional regression suite, read from main like every rule. The merge job runs it when grading, without the files matching `acceptance_tests` (an open task's acceptance tests fail on purpose; each task's `accept` runs them instead). In `merge_mode: person` the runner's `factory/test` gate runs the same grade (`mergejob.grade_head`: main's rules at one pinned SHA, scope, `test_cmd`, every landed task's `accept`, then the task's own, or a spec's failing-first tests), so a project without CI still has a test gate; in `merge_mode: job` the merge job's `factory/grader` grades instead. PR code runs with no token or model key, inside `FACTORY_GRADE_WRAPPER` when set. |
| `grade_setup_cmd` | `""` | Runs first in every grading worktree, before `test_cmd` and any acceptance test, read from main like every rule: e.g. `npm ci` for a Node project. A grading worktree is a fresh checkout with no installed dependencies; without this an acceptance test that cannot even load reads as one that fails before the code exists. A non-zero exit fails the grade. |
| `agent_env` | `[]` | Extra environment variable names an agent may see. Everything else is dropped; names containing `TOKEN` or starting with `FACTORY_` are never passed. Agents need no API key: they run in the model CLI (Claude Code or Codex) signed in once on the machine. Add a key name here only if you choose to bill an API key instead. |
| `max_failures` / `max_review_rounds` | `3` / `3` | After this many on one side of a card, the card goes to a person. |
| `agent_timeout_minutes` | `60` | A run past this is stopped and counts as a failure. |
| `parallel` | `1` | Cards worked at the same time (each in its own worktree). |
| `sandbox` | `{"runtime": "none"}` | Sandbox (FK-406). `runtime`: `none`, `docker` or `podman`; `image`: one with python3, git and the model CLIs (you build it); `user` (`auto`: your uid, never 0; else numeric `uid:gid`); `network_allow`: hosts the HTTPS proxy may reach, e.g. `["pypi.org", "*.pythonhosted.org"]`; `network_ports` (`[443]`). Memory, CPUs and disk come from `agent_budget`; the disk watch also stops a container when the disk holding `.factory/boxes` falls below `min_free_mb` (`1024`) free, since a deleted-but-open file is not in the box's listing (for a hard per-box limit, give that directory a filesystem with quotas). A runtime turns the credential relay on. Kernel hardening (module loading, lockdown) is the host's and the runtime's: prefer a rootless or VM-backed runtime when agents may be hostile. |
| `relay` | `false` | Credential relay (FK-407). On (and always with a sandbox runtime), an agent gets no GitHub token and no model key: it gets its own unix socket, and pushes, opens its PR, submits its review, reads GitHub and uses the store through `relay_client.py`, as the card and role the runner stamped on that socket; a store change may name only that card's own tasks (`<n>`, `<n>.s` and children split as `<n>.<x>`), and the session closes when the run ends. Model calls go through a loopback listener that the relay forwards with the key it holds. Without the sandbox the agent still runs as your user, so this is not a boundary. |
| `records_dir` | `.factory/records` | Where the runner keeps the hash-chained run records. A folder outside the repository is best. |
| `monitor_cmd` / `monitor_timeout_seconds` | `[]` / `30` | Optional command that reads `{"source", "text"}` and prints `ok` or `flag <reason>`; errors count as flags. |
| `alert_issue` | `0` | Issue number where monitor flags are posted as one comment per run (0: records only). |
| `agent_budget` | 2048 MB, 1 CPU, 4096 MB disk per agent; 1024 MB reserve | Per-agent budget (FK-415). At most min(`parallel`, what the machine's memory, CPUs and free disk hold) agents run at once; a card with no free slot waits, is not counted as failed, and `status` says why. `0` switches a resource off; `host_memory_mb`, `host_cpus` and `host_disk_mb` override what the machine reports. |
| `hook_mode` / `hook_rules` | `enforce` / `{}` | `observe` lets every tool call run and records what the pre-tool hook would have blocked; nothing counts, parks or halts. `hook_rules` maps a hook rule (as named in the run's events, e.g. `push-main`, `task-paths`, `classifier`) to `halt`, `block` or `observe`, in either mode. |
| `classifier_cmd` / `classifier_timeout_seconds` | `[]` / `10` | Optional command that judges each tool call from `{"tool_name", "tool_input"}` on stdin and prints `allow` or `block`. Empty uses the built-in rules. Errors and timeouts block. |
| `secret_scanner` | `auto` | `auto` uses gitleaks when installed, `gitleaks` requires it, `builtin` uses two fallback patterns. |

The runner always posts a `factory/scan` status on each PR head: a scan of the added lines for secrets (gitleaks)
and for private details secret scanners miss (home-folder paths, private host names, session ids, e-mail addresses,
and names listed in the untracked `.factory/local-leak-terms.txt`).

## Commands

| Command | What it does |
|---|---|
| `init [--apply] [--labels] [--train [--ci-workflow F]]` | Writes config, card template and ignore lines; creates labels. `--train` also installs the merge train. Dry run without `--apply`. |
| `doctor` | Checks the config, that each token logs in as its account, and that the model commands exist. |
| `protect [--apply]` | Shows, then sets, branch protection on the main branch. With `owners` set it first commits `.github/CODEOWNERS` on main, giving `.github/`, `.factory/` and `kit_paths` to the owners, and requires code-owner reviews; lines outside its own block are kept. Once main is protected, a needed CODEOWNERS change is printed for a pull request instead. `doctor` reads both back. |
| `run [--once] [--card N] [--interval S]` | The loop. One runner at a time (lock file). |
| `status` | Every open card: stage, PR, checks, reviews, next step. |
| `health` | LAND ON MAIN readings with limits: merges to main, never-merge or stale PRs, PRs with no path to main, custody branches with no PR, unpushed work, PRs open over 2 days or over 400 lines, `decision` issues past 24 h or with no `Default:` line, merged branches left over 7 days. Exits 1 when any fails or cannot be read. |
| `health --post` | The same readings plus cards by state, percent done, spec freshness (`spec_files`) and owner asks (`ask_label`), written into one pinned "Factory health" issue that is edited in place. At most 3,000 characters, with no names or paths. |
| `scan PATH...` / `scan-diff BASE [HEAD]` | The privacy and secret scan, on files or on the lines a change adds. |
| `task-lint [DIR...]` | Checks task manifests (`docs/tasks/<id>/task.json`: id, parent, kind, paths, accept, risk, depends) and their `contract.md`. |
| `merge-job [--once] [--dry-run] [--hosted] [--grade-only] [--clear]` | The merge job: rules from main, scope, risk, grading in a clean worktree of main plus the PR, approvals on the exact head (or carried over clean merges of main, below), squash merge ending `Task: <id>` when `merge_mode` is `job`. A branch behind main that merges cleanly is merged at its approved head, not updated, unless protection requires up-to-date branches (in `merge_mode: job`, `setup` no longer asks for that). After each merge the job compares main's new tree with the tree it graded; on a mismatch it halts, health goes red, and nothing more merges until a person checks main and runs `--clear`. `--hosted` reads the grading workflow's check and runs no PR code; `--grade-only` grades a `pull_request` event and writes nothing. Without `--hosted` the job would run PR code on this machine, beside its token, so it refuses unless the operator sets `FACTORY_GRADE_WRAPPER` in the job's environment to a JSON container argv prefix that each graded command runs inside, for example `["docker", "run", "--rm", "--network=none", "-v", "{work}:/src", "-w", "/src", "python:3.12-slim"]` (`{work}` is the composed tree, which the container must be able to write). It is never read from a config file. The kit cannot check that the container isolates; the operator vouches for it. In `job` mode it merges only when `doctor` finds protection complete: `factory/grader` and `factory/review` required, administrators included, and merging restricted to the merge account alone (a workflow change then needs an admin to lift protection on purpose). Rules and approvals are read again right before the merge. An approval of an earlier head carries to the current one only when every step between them is a merge commit whose first parent is that head and whose second is on main, git resolves it by itself to exactly the commit's tree, the PR's own diff against its merge base is byte-identical, and the grade (or, for the runner, the checks) is green on the new head; any other new head is reviewed again. The parents, main's history and the merge base come from GitHub, not the checkout. GitHub's own protection still wins: when it refuses a merge on carried approvals, that head needs approvals of its own. |
| `prd-table [--check FILE]` | The task table generated from main (manifests and `Task:` trailers); `--check` fails when a file's table differs. |
| `train build [--max N]` / `train land ...` | The merge train by hand; normally its workflow runs it (see Merge train). |
| `deploy-check SHA` | Passes only for a commit on protected `origin/main`; notes and files grant nothing. |
| `fragments check [--base REF]` / `fragments render` / `fragments table DIR` | One file per PR for files every PR would edit, so merging one PR never puts the others into conflict (and never voids their approvals). `check` refuses a PR that edits a `fragments.shared` file (default `CHANGELOG.md`) instead of adding its own file under `fragments.dir` (default `changes/`); only a release PR may, and its outputs must equal exactly the render of the files it deletes. Fragments are add-only, and new learnings are unnumbered files under `docs/learnings/` that `render` numbers into `docs/LEARNINGS.md`. `render` folds the fragments into the `## [Unreleased]` section of `fragments.into` under their `###` headings and removes them. `table` prints a markdown table from a folder of `key: value` files, one row per file. Hosted: `templates/workflows/factory-fragments.yml`. |
| `resume` | An owner lifts the team halt a security-class block set (the reason is printed and recorded). |
| `release-card ISSUE [--choice drop\|simpler\|more\|retry]` | A person answers a parked card. `more`: `max_failures` more attempts on the side that ran out, once per card. `simpler`: the card waits for its task to be cut smaller. `drop`: the card is closed as dropped. `retry`: a card that waited past its deadline runs again. |
| `records verify` | Checks the run records' hash chain; exits 1 on any edit, deletion, reorder or cut-off tail. |
| `review-run ID` | Replays run ID's records through the current hook, classifier and monitor; exits 1 with flags. |

**Coordination store** (`.factory/factory.db`, SQLite; who is doing what, never an input to merging). The runner
sets `FACTORY_ROLE` (`lead`, `builder`, `reviewer`, `runner`; a person is `owner`) and `FACTORY_AGENT` for each
agent; each role writes only its own tables. Exit 3 means nothing is claimable.

| Command | What it does |
|---|---|
| `db init` / `db check` / `db stats` / `db rebuild` | Create the store; show schema, integrity, grants per role and limits; counters; rebuild it from main and GitHub. |
| `mirror [--no-github]` | Record `Task:` trailers on main as landed, and each labelled issue #n as root task `n` with spec task `n.s` (parked as needs-info until the card has a Goal and an Acceptance). The runner does this every poll. |
| `heartbeat` | An agent says it is alive (a claim needs a fresh heartbeat). |
| `next [--claim]` / `claim [ID]` | List what this agent may claim and why not; claim one atomically (45-minute lease). |
| `order [ID] --to BUILDER` | The card a builder takes next, or why none: a builder with `wip_cap` (default 2) unlanded PRs takes no new card. |
| `renew ID` / `release ID` / `submit ID` / `park ID REASON` | Keep, give back, hand to the merge job, or park a held task. |
| `park ID REASON --infeasible` | A difficulty verdict: the first re-offers the task to another agent; a second agent's verdict parks it. |
| `split ID --child ID=GLOB[,GLOB]` | A builder splits its task into children inside its paths (caps on depth and children). |
| `task add ID [...]` / `task priority ID N` / `unpark ID` | The lead adds work, orders it, reopens parked work. |
| `drop ID` | A person drops a task; agents can only park. |
| `announce TEXT` / `assign AREA [...]` | The lead's orders to the team and area owners, captains and crews; `--swarm N` lets N agents split the task AREA. |
| `note TEXT --plan --task AREA` | The captain's plan for an area, shown on the board and in the reminder. |
| `note TEXT [--task ID] [--ask]` / `answer QID TEXT` / `notes` | The open board; `--ask` puts a question to the lead. |
| `board [--json]` / `reminder` / `reap` / `stats` | The whole picture from the store; the lead's reminder; reopen expired leases; counters. |
| `run --agents N [--hours H] [--once]` | The store runner: N builder agents in parallel, each in its own worktree, pull tasks from the store; the runner reaps, mirrors, beats for them, tells each its time and budget left, and reopens a killed agent's task for another. Its log and lock are rows in the store. |
| `run --resume RUN [--extend-hours H]` | Restores a killed run from the store: its agents keep their claims (leases renewed before any reaping, so nothing is claimed twice) and notes, and the deadline moves by H hours. |
| `stats --html FILE [--no-github]` | The activity report: per-table row counts with reads and writes, the task tree and how it grew over time, where each agent is, and open PRs with their `Task:` line. One self-contained HTML file. |
| `digest [--every HOURS] [--hours H] [--json] [--post ISSUE]` | The owner digest: parked tasks (infeasible marked), difficulty-verdict disagreements, blocks and open questions. With `--every`, writes one only when HOURS have passed since the last, so cron or a loop can call it every poll. |

Read [docs/HOW_IT_WORKS.md](../../docs/RUNNER.md) for the exact rules of each stage. Where the kit is going next (v0.4: a merge job, atomic claims, open-source scale) is in [docs/DESIGN.md](../../docs/DESIGN.md).

## What it does not do

- It does not merge, deploy, or change repository settings other than through `protect --apply` and `init --labels`.
- It does not keep a database or a dashboard: labels, the PR, statuses and one runner comment per issue are the state.
- It does not judge code quality itself: that is the reviewer model's job, and the person's at merge.

## History

The earlier, much larger kit (v0.2: a failure register, lints for long-form contracts, ledger tools) was removed in
v0.4. Its learnings, register and cycle are kept in [docs/history](../../docs/history/README.md); its code is in the git
history.

## License

Apache-2.0. See [LICENSE](../../LICENSE) and [NOTICE](../../NOTICE).
