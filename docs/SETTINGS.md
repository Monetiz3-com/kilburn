# Settings

> **Kilburn**: From functional spec to finished software, built and checked by two AI models.

**What this page is.** The reference for every setting Kilburn reads from `.factory/config.json`: its default, its kind, the values it allows, who reads it and what a wrong value costs.

**Who it is for.** The owner, who answers the questions set-up asks, and the engineer who changes a setting later.

**How to find a thing.** Look the setting up by name in the table of its group (the contents below); every table has the same columns.

## Contents

- [Accounts and who may approve](#accounts-and-who-may-approve)
- [Models and jobs](#models-and-jobs)
- [Checks: the gate](#checks-the-gate)
- [Approval, risk and landing](#approval-risk-and-landing)
- [Release](#release)
- [Adoption and cut-over](#adoption-and-cut-over)
- [Plan, cards and limits](#plan-cards-and-limits)
- [Page and summary](#page-and-summary)
- [The guard and the container](#the-guard-and-the-container)
- [Commands the kit runs for the project](#commands-the-kit-runs-for-the-project)
- [The settings that hold an object](#the-settings-that-hold-an-object)
- [Environment variables](#environment-variables)

`.factory/config.json`, on `main`. Anything left out takes its default. This page lists every setting: what it means,
its kind, its default, the values it allows, the step that reads it and what goes wrong if it is wrong. The test
`tests/test_settings_doc.py` holds it to `DEFAULTS` in `scripts/sfk/common.py`: a setting added, removed or changed
there fails the test until this page says the same.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

The owner never edits the file: set-up (`factory setup`) writes it, and a later change goes through a pull request the
owner approves. After the cut-over the factory lands that pull request itself, once the file passes the same check
set-up uses and the owner approved that exact version on the page, which shows each changed key with its old and new
value and names first the ones that turn a guard off or widen what runs. A setting that is not on this page is refused, with the nearest name suggested. A wrong kind or a
value that is not allowed is refused too, never replaced by the default.

**How to read the tables**

- *Kind*: `choice` (one of a few words), `yes/no`, `whole number`, `number`, `text`, `text or list`, `list`, `object`.
- *Read by*: the steps of the process that use it (set-up, plan, queue, runner, machine, page, release, adopt, guard,
  learn, upkeep for the kit's own change notes; `everywhere` for a setting every step needs). `; from main` means the merge job reads it from `main` and never
  from a pull request or the local copy, so a change cannot edit its own judge.
- A default shown as `(N entries)` is longer than a line: the entries are in `DEFAULTS`.


## Accounts and who may approve

Who acts, and under which GitHub login or name. Authority comes from the account, never from a model's name.

| Setting | Default | Kind | Allowed | Read by | Meaning |
|---|---|---|---|---|---|
| `repo` | `""` | text | text | everywhere | The repository, as `owner/name`. Left out, set-up takes it from `origin`. **If wrong:** The factory reads one repository and writes to another. `doctor` refuses a folder that is a copy of a different one. |
| `main` | `"main"` | text | text | everywhere | The name of the main branch. **If wrong:** Every comparison and every landing uses the wrong branch. |
| `local_origin` | `false` | yes/no | true or false | set-up | True: this project's origin is a folder on this computer, not GitHub (the kit's own demo and trials). The kit then pushes to the address it recorded at its first push, and refuses with "nothing was pushed" when origin is a different one. False with `repo` set: every push goes to `https://github.com/<repo>.git`, whatever the project's own git settings or origin say. **A push reads `repo` and this setting from the settings on main, never from the local file**, so a value in the local file changes nothing for a push; a project with no settings on main yet is pushed to its origin, and the kit records that address at the first push. Set-up turns it on when `origin` is a folder on this computer. `doctor` says one line when it is on, `repo` is set and the origin is on GitHub. Every push the kit makes (`plan open`, lessons, releases) works this way. A push reads this and `repo` from main, never from the local file. **If wrong:** On a GitHub project it must stay off: turned on, a project whose origin was rewritten could receive its pushes. The merge job does not hold it as one of its rule keys; the push reads it from main itself. |
| `label` | `"factory"` | text | text | runner, queue, page, machine, set-up | The label that marks a card as the factory's. Set-up picks another if open issues already carry it. **If wrong:** Issues that are not the factory's are taken for cards, or cards are missed. |
| `accounts` | (5 entries) | object | an object | set-up, runner; from main | The GitHub logins the roles act as (sub-keys below). `builder`, `reviewer`, `reviewer2` and `merger` must all differ, unless `accounts_pool` is `two`. **If wrong:** Set-up, `doctor` and the runner's commands refuse; the checks machine does not check this. |
| `tokens` | (5 entries) | object | an object | set-up, runner | The NAME of the environment variable that holds each role's token (sub-keys below). A token is never written to a file. **If wrong:** The role cannot act on GitHub: `doctor` says the token does not work. |
| `owners` | `[]` | list | a list of text | set-up, machine; from main | Who approves: the GitHub login each owner signs in with (set-up asks for it and shows the login this computer is signed in as). It is the name on the approval page, and the owners file that protects `.github/`, `.factory/` and the kit names it, which GitHub honors only for a login with write access: `protect --apply` refuses, before it writes anything, when none of the names is such a login. What is said to the team in writing counts as the owner's only when the name is the owner's GitHub login, in real mode with agents in a container: any other name fails safe, and what is said stays "not confirmed" until the owner presses. Never empty, never an agent's account. **If wrong:** Set-up refuses an agent's account; with none, nothing can be approved. |
| `accounts_pool` | `"three"` | choice | `three`, `two` | set-up, machine; from main | `three`: builder, reviewer, reviewer2 and merger are different accounts (the stronger arrangement). `two`: account one builds; account two reviews and lands and may be the runner, so the factory's reviews are posted under its name; reviewing and landing are kept apart by the keys' powers, which Kilburn tests before it starts and again when a key changes (see [TWO-ACCOUNTS.md](TWO-ACCOUNTS.md) for the three keys). An organisation may have to allow fine-grained tokens (not yet shown on a real run). **If wrong:** A reviewing key that can do more than review stops every agent from starting. |
| `approval_accounts` | `[]` | list | a list of text | machine; from main | Other identities whose approval counts as an owner's, such as the cloud approval function's. An agent account is refused. **If wrong:** An identity that is not listed cannot approve; one that is an agent is refused. |
| `commit_emails` | `{}` | object | an object | runner | Account role to commit e-mail. Default for each: `<login>@users.noreply.github.com`. **If wrong:** A real address in a commit shows to everyone once published. |

## Models and jobs

Which model does which job. The secondary side writes specs and builds; the primary side approves specs and reviews code.

| Setting | Default | Kind | Allowed | Read by | Meaning |
|---|---|---|---|---|---|
| `models` | (2 entries) | object | an object | set-up, runner | The model tool of each side (sub-keys below). The prompt is sent on stdin. **If wrong:** `doctor` finds the tool missing or not signed in, and no agent can work on that side. |
| `profile` | `""` | choice | `""`, `cross-family` | everywhere | `cross-family` forces two model families and `spec_review: always`, over any hand-set value. Empty: one family is fine. **If wrong:** With `cross-family` and one family on both sides, set-up, `doctor` and the runner's commands refuse. |
| `require_two_families` | `false` | yes/no | true or false | set-up | The reviewing model must be a different family from the building one, without the rest of the profile. **If wrong:** Both sides on one family are refused (by set-up, `doctor` and the runner's commands) when true. |
| `spec_review` | `"risk"` | choice | `always`, `risk`, `never` | runner | When the primary model must approve the spec pull request. **If wrong:** Too loose and a spec reaches the owner unreviewed. With `profile: cross-family` it is forced to `always`, whatever is written here. |
| `other_family` | `{"primary": "secondary", "secondary": "primary"}` | object | an object | runner | When a side runs out of attempts, the same job runs once with the model on the other side of this map. **If wrong:** It must name the other entry of `models`; otherwise the settings are refused. |
| `jobs` | (6 entries) | object | an object | set-up, runner; from main | Which side runs each job and which model name it uses (sub-keys below). Empty model: the tool's own default. A job may also name a `tier` (`quick`, `standard` or `strongest`): it runs at that level only when the tool's own answer (a tiny request the kit makes to the tool) says the level works, and one level up on a card's second attempt; any other tier is refused. **If wrong:** An unknown job name, or a side that is not `primary` or `secondary`, is refused. |
| `agent_timeout_minutes` | `60` | number | a number above zero | runner | An agent run past this is stopped and counts as a failure. **If wrong:** Too short: good work is cut off. Too long: a stuck agent holds a slot. |
| `signin_timeout_seconds` | `60` | number | a number above zero | set-up | How long `doctor` waits for each model tool to answer one short test request. **If wrong:** Too short: a slow tool is reported as not signed in. |
| `install_targets` | `{}` | object | an object | set-up | Overrides where a model tool keeps its skills and its instruction file, by tool name. **If wrong:** Skills are written where the tool does not read them. A path outside the project or the home folder is refused. |

## Checks: the gate

What judges a change. Most of these are read from `main`, so a change cannot edit its own judge.

| Setting | Default | Kind | Allowed | Read by | Meaning |
|---|---|---|---|---|---|
| `test_cmd` | `""` | text or list | text or a list | machine, set-up; from main | The project's regression suite. The machine runs it when grading, without the files that match `acceptance_tests`. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Empty: no regression suite runs. Wrong: every grade fails or passes for the wrong reason. |
| `fast_check_cmd` | `""` | text or list | text or a list | machine, runner; from main | One quick command that starts the project and runs a small part of its tests. The builder is told to run it first and before it pushes; the grade runs it before the full tests, so a build that breaks it is told so before the gate runs. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Empty: nothing changes, the gate runs everything. Wrong: every grade fails at this check. |
| `accept_scope` | `"all"` | choice | `all`, `affected` | machine; from main | Which landed tasks' acceptance commands a grade runs. `all` runs every one (today's promise). `affected` runs the change's own and those of landed tasks the change reaches (its files, or files that import them, under the task's `paths`); where the reader cannot tell, every one runs. With `affected`, a change runs every landed acceptance command (not only the ones it reaches) when it touches a file that builds, pins or configures the project (build, lock and dependency files, the project's test settings, the factory's own folders, a path of `acceptance_paths`), test data (fixtures, test resources, snapshots, anything under `src/test`, `resources` or `test-data`), a file no task owns, a data, template or non-code file, or a language the map does not follow; when it deletes or renames a file; and whenever the map cannot tell. A change that only touches documentation (Markdown, reStructuredText, text and image files, `LICENSE`, `CHANGELOG`) outside the `src`, `test`, `tests`, `resources`, `spec`, `e2e` and `__tests__` folders (any case), and outside the folders above that run everything (the factory's `docs/plan`, `docs/program` and `docs/tasks`, `.github`, `config`, `project`, fixtures, test data and snapshots), runs none of the landed ones; a `requirements.txt` is a build file, not documentation. `full_run_hours` then sets how often everything runs on main, and a release waits for a full run that passed on its exact commit. **If wrong:** `affected` with a wrong map runs too few: the full run (at least every `full_run_hours`) catches it later. |
| `full_run_hours` | `24` | number | a number above zero | machine; from main | The most hours between full runs of main (every gate, every landed acceptance command). **If wrong:** Too long: a break found late. |
| `grade_setup_cmd` | `""` | text or list | text or a list | machine; from main | Runs first in each grading worktree, for example `npm ci`. A non-zero exit fails the grade. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Without it a fresh checkout has no dependencies and tests fail before the code exists. |
| `gates` | `[]` | list | a list of objects | machine, set-up; from main | One gate per build tool, each an object `{name, paths, profile, cmd, setup_cmd, timeout_minutes, servers, launcher, module}` (`servers`: the names of the servers the gate needs; `launcher`: what starts its build tool, a wrapper script of the project, instead of the profile's bare `sbt`, `mvn` or `gradle`; `module`: the sub-project the gate's tests run in, put the way the tool names one): a lower-case name, the folders it guards, and the command that runs it. A change runs the gates whose paths hold a file it changes or a file that imports one; every gate runs in the full run (at least every `full_run_hours`) and before a release. Each gate's own acceptance tests are judged by its own test tool, and a spec whose new acceptance tests fall under gates that use different test tools is refused ("cut the task by gate"). Empty: `test_cmd` is the one gate. **If wrong:** A path that is too narrow leaves a change's files unguarded; an unreadable entry is refused by name. Each gate's profile adds its acceptance tests to the set builders may not change, so a broad `acceptance_tests` glob in a profile fences off every test it matches. The gate of a file is the most specific one that holds it, never the first listed: the one whose paths name it most narrowly (`py/**` before `**`); a catch-all gate (`**`) yields an acceptance test to the gate whose test tool names it; two gates that name a test equally are refused, naming both. |
| `gate_env` | `[]` | list | a list of text | machine; from main | The settings (capital letters, digits and underscore; none that looks like a secret) (`JAVA_HOME`, `SBT_OPTS`, `MAVEN_OPTS`...) a graded command may pass through from the machine, besides the allowlist. Names only: the value is the machine's, never the change's, and the whole value reaches the change's tests, so a variable that carries a password (a JVM option such as `-Dpassword=...`) must not be listed. A listed name whose value has the shape of a key or token is not passed, and the command's log says which; a long random key with no known shape (a long cloud secret, a bare hex token, a base64 blob) and a plain password are not caught. **If wrong:** A missing name makes a JVM build fail to start; a secret name is refused. |
| `gate_cache_dir` | `""` | text | text | machine; from main | A folder on the machine, or empty. Where what the build tools fetched (`.m2/repository`, `.ivy2/cache`, `.ivy2/local`, `.sbt/boot`, `.gradle/caches`, `.gradle/wrapper`, `.npm/_cacache`, `.cache/coursier`) is kept between gate runs; their settings and credential files are never copied. A run works on its own copy; only main's own green full run replaces what is kept. **If wrong:** Empty: every run uses the machine's own home. |
| `gates_unproven_ok` | `[]` | list | a list of text | set-up, adopt, machine; from main | Gates (by name, as `gates` names them; `tests` for a project with one test command) whose tests set-up could not show to catch a planted fault, which the owner accepted knowing so. A change touching only files they guard is graded with that said, and the page keeps a standing line. **If wrong:** Listed without being accepted: a language is trusted that was never proven. Not listed: set-up stops at it. |
| `own_keys` | `[]` | list | a list of text | set-up; from main | Names of settings the project keeps in this file for its own use: the kit never reads them and does not refuse them. Set-up lists every key it finds that it does not know, and says which look like a setting of the kit. **If wrong:** A mistyped setting listed here is ignored instead of refused, so the owner is told which keys look like one; a key that appears later is still refused. |
| `test_timeout_minutes` | `30` | number | a number above zero | machine, runner, set-up; from main | How long the tests may take, services included, before they count as too slow. **If wrong:** Too short: a good change fails as too slow. |
| `format_cmd` | `""` | text or list | text or a list | set-up, runner | The command that formats a file the way the project's own checks want. `{files}` stands for the paths, else they follow the command. A formatter the kit knows (Ruff, Black, isort, Biome) is given only the kinds of file it is for; any other command is given every kind, and a JSON file it leaves unreadable is put back as the kit wrote it. It runs from the project's root, so a path inside the repository (a script under `tools`) works as it does for the kit's other parts. **If wrong:** Files the kit writes turn the project's own format check red. A formatter that fails never stops the kit; it says so. |
| `project_checks` | `[]` | list | a list of text | set-up | Commands that must stay green while set-up and install change the project. One that passed before and fails after undoes everything. The owner's own settings file in their home folder is read by the owner's own run of the tests, not by the gate, which runs with its own home. **If wrong:** Empty: set-up cannot tell that it broke the project. |
| `gate_profile` | `"python-unittest"` | text | text | machine; from main | The gate for the project's test tool, a file of `profiles/` in the kit (or of a pack on main): `python-unittest`, `python-pytest`, `ts-vitest`, `ts-jest`, `sbt`, `maven`, `gradle` or `shell`. It fills the acceptance settings that are not set by hand; each is held by recorded output of its tool. **If wrong:** An unknown name is refused. A wrong one runs the wrong test command. |
| `acceptance_paths` | `["tests/acceptance/**"]` | list | a list of text | machine, runner; from main | Where acceptance tests live; only spec and interface tasks may change them, and a helper there is never the code a task builds, in whichever folder it is. Left out, it is the folders of `acceptance_tests` (the gate profile's, for a JVM project: `**/src/test/scala/acceptance/**`). **If wrong:** A builder could edit the tests that judge its own work. |
| `acceptance_tests` | `["tests/acceptance/**/test_*.py"]` | list | a list of text | machine, runner; from main | Which added files are acceptance tests (globs). This is where a project says where they live: a gate profile only supplies a default for a language, and what it assumes of a build tool's layout (a source set `src/<name>/scala/`, so a test in `src/it/scala/` gets its class) does not decide it. **If wrong:** A new acceptance test is not recognised, so it is not required to fail first. |
| `acceptance_test_cmd` | `"python3 -m unittest {path}"` | text or list | text or a list | machine, runner; from main | Runs one acceptance test file; `{path}` is the file. A new one must fail. **If wrong:** A command that passes before the code exists is refused: a new acceptance test "must fail" first. |
| `acceptance_fail_codes` | `[1]` | list | a list of whole numbers | machine; from main | Exit codes that mean it ran and the verdict was failed. **If wrong:** A crash is taken for a verdict, or a verdict for a crash. |
| `acceptance_norun_patterns` | (6 entries) | list | a list of text | machine; from main | Regular expressions (one output line each) that mean "did not run": syntax, import or collection errors, no tests, a runner the interpreter has not got. **If wrong:** A test that never ran counts as one that failed for the right reason. |
| `acceptance_ran_patterns` | `["^Ran [1-9]\\d* tests? in ", "\\b[1-9]\\d* failed\\b"]` | list | a list of text | machine; from main | Regular expressions, one of which must match for a run to count as a verdict. Empty switches the check off. **If wrong:** A crash at module level, with no summary line, counts as a pass or a fail. |
| `acceptance_passed_patterns` | `["^OK\\b"]` | list | a list of text | machine; from main | Regular expressions, one of which must match a line of the runner's own report for a run to count as a pass; the exit code must be zero as well. Each runner's profile carries its own, recorded from the real tool. Empty: the exit code alone is the pass (`sh` prints no report). **If wrong:** Too loose, a run that printed no success line is a pass; too strict, a real pass reads as "did not run". |
| `acceptance_failed_patterns` | `["^FAILED \\(", "^(FAIL|ERROR): "]` | list | a list of text | machine; from main | Regular expressions, any one of which matching a line of the runner's own report makes the run a failure whatever the exit code says (an exit code rewritten to zero after a failing run is still a failure). Each runner's profile carries its own. **If wrong:** Too few, a failing run whose exit code was rewritten counts as a pass; too many, a pass that prints a matching word reads as a failure. |
| `acceptance_empty_patterns` | `[]` | list | a list of text | machine; from main | Regular expressions for the lines that say no test ran in one part of a project (an aggregate's other modules). They make a run "did not run" only when no passed or failed line shows anywhere in the output; a real failure beside them is a failure. **If wrong:** Too wide, a real failure is read as nothing ran; empty, an aggregate's empty module hides a failure behind "did not run". |
| `runner_files` | `[]` | list | a list of text | machine; from main | Globs of the files a test runner loads by itself to decide how it runs (`pytest.ini`, `jest.config.*`, `project/**` of sbt, `.mvn/**`, `init.gradle`, ...). A build that adds or changes one is refused; the kit's profiles carry theirs, and every profile counts, whichever language the build is in. **If wrong:** A build could plant a runner setting that prints a pass and ends the process. |
| `runner_lines` | `{}` | object | an object | machine; from main | For a file the build shares with the runner (`package.json`, `pyproject.toml`, `build.sbt`, `pom.xml`, `build.gradle`): each glob with a regular expression of the lines that set the runner. A change to those lines is refused; a change to any other line (the dependencies) lands. **If wrong:** Too narrow, a runner setting slips through; too wide, a build cannot change its own dependencies. |
| `judge_cmd` | `""` | text or list | text or a list | machine; from main | The command that judges an acceptance test in isolation, with `{python}` (an interpreter found outside the tree), `{test}` (main's copy of the test, in a folder beside the tree), `{judge_dir}` (that folder: main's files) and `{settings}` (main's settings file for the runner, or an empty one). Empty: the test runs in the tree with `acceptance_test_cmd`, and the files a runner loads by itself are guarded by `runner_files` and `runner_lines`. The two Python profiles carry one. **If wrong:** A command that reads the tree puts the change in the runner again. |
| `judge_settings` | `[]` | list | a list of text | machine; from main | The names of the runner's settings files, in the order the runner prefers them; the judge reads the first one main has. **If wrong:** The judge runs with an empty settings file, and a project's own settings do not apply to its acceptance tests. |
| `judge_plugins` | `[]` | list | a list of text | machine; from main | Modules the isolated judge loads by name (`PYTEST_PLUGINS`) because the judge does not load plug-ins by itself: installed plug-ins the acceptance tests need, such as `anyio.pytest_plugin` or `pytest_asyncio.plugin`. Only main names them, never a change. **If wrong:** A plug-in left out, and the tests that need it fail in the judge; one named that the project does not have, and the judge stops with an import error. |
| `judge_env` | `{}` | object | an object | machine; from main | Variables the judge's environment gets besides the allowlist (the runner's own switch for plug-ins found by itself). **If wrong:** A runner finds plug-ins on the machine it runs on, and the verdict depends on what is installed there. |
| `hidden_checks_dir` | `""` | text | text | machine, guard; from main | A folder on the checks machine, outside the repository, with checks the builder never sees. Grading runs hidden checks whenever this is set; `hidden_source_dir` and `hidden_sync_cmd` are needed only by `factory hidden sync`. Set-up names `/var/lib/factory/hidden` on a machine that lands work. **If wrong:** Inside the repository or readable by agents, the checks are not hidden. `doctor` warns unless the checks run on the machine. |
| `hidden_source_dir` | `""` | text | text | set-up | The planning side's folder of hidden checks that `factory hidden sync` copies, outside the repository. **If wrong:** `hidden sync` refuses: nowhere to copy from. Without hidden checks the other model's review of every build is the guard. |
| `hidden_sync_cmd` | `""` | text or list | text or a list | set-up | The command `hidden sync` runs, with `{src}` and `{dst}` filled in, for example `rsync -a {src}/ {dst}/`. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** `hidden sync` refuses when it is missing or fails. |
| `hidden_check_cmd` | `"sh {path}"` | text or list | text or a list | machine; from main | Runs one hidden check; `{path}` is the file. **If wrong:** A check cannot run if the container cannot read the folder. |
| `required_checks` | `[]` | list | a list of text | machine, runner | Check names that must pass on the head, besides the runner's own gates. Empty: every counted check present must pass. **If wrong:** A required check that never reports holds every change. |
| `status_creators` | `[]` | list | a list of text | runner, set-up | CI accounts whose commit statuses count. Others are ignored. `factory/scan` and `factory/test` count from one login only: the runner's, or with `checks_on: machine` the landing account's. **If wrong:** A CI that posts statuses and is not listed: its failures stop counting. `doctor` warns about each one it ignores. |
| `checks_on` | `"runner"` | choice | `runner`, `machine` | machine, runner, page; from main | Who runs the scan and test gates: `runner` (its pass) or `machine` (the checks machine, on the exact head in a clean checkout). **If wrong:** On `machine` with no machine running, nothing is graded and the page says so. |
| `gate_servers` | `[]` | list | a list of text | machine, runner; from main | The names of the servers the tests need, started from their recipes in the project's pack on main around the grade, the gate proof and adoption, and stopped after (a recipe: `.factory/packs/<pack>/servers/<name>.json` with `start`, `ready`, `stop`, `limit_seconds`, `needs`, `env`, `for`; see [FORMATS.md](FORMATS.md)). **If wrong:** A name no recipe has: nothing is graded and the page says which. |
| `day_limit_tokens` | `{}` | object | an object | runner | The most tokens a model family's tools may report in a day (a number above zero for the family a model entry names, such as `claude`); at the limit no new run of that family starts until enough of its use is a day old, and the page says so. Added up from the runner's `Factory use:` comments on GitHub. **If wrong:** Too low: work waits for the day. A tool that reports no tokens counts nothing here: use the minutes. |
| `day_limit_minutes` | `{}` | object | an object | runner | The same limit in agent minutes, for a tool that reports no tokens. **If wrong:** Too low: work waits. |
| `agent_servers` | `[]` | list | a list of text | runner | The names of the servers the kit starts for an agent run that runs tests (builder, re-cut, spec writer): on the machine in practice mode, inside the agent's own container in real mode; ended after the run. An agent never starts a server itself: the hook refuses it. **If wrong:** A name no recipe has: the run does not start and the card waits for a person. |
| `gate_servers_deadline_minutes` | `60` | number | a number above zero | machine | Servers that do not start for this long join the page's "held" items. **If wrong:** Too short: a slow start is reported as a fault. |
| `gate_deadline_minutes` | `60` | number | a number above zero | page | A card waiting at the gate for checks that never arrive becomes a page item after this long. **If wrong:** Too long: a stuck card waits unseen. |
| `gate_measured_seconds` | `0` | number | a number above zero, or zero | adopt, machine; from main | The slower of the two gate runs `factory adopt` timed. The gate's time limit is twice it when that is longer than `test_timeout_minutes`. **If wrong:** Zero: only `test_timeout_minutes` applies. A small value never shortens the limit, which is the larger of the two. |
| `secret_scanner` | `"auto"` | choice | `auto`, `gitleaks`, `builtin` | guard | `auto` uses gitleaks when installed, `gitleaks` requires it, `builtin` uses the kit's own patterns. **If wrong:** `gitleaks` with the tool missing refuses every scan. |
| `id_pattern` | `""` | text | text | set-up, machine; from main | A regular expression one whole requirement id matches, to keep the project's own ids. Empty: the default `R-<n>`. Task ids are card numbers whatever it says. **If wrong:** An invalid expression is refused; one that matches too much lets ids collide. |

## Approval, risk and landing

Who must say yes before a change lands, and how a landing is done.

| Setting | Default | Kind | Allowed | Read by | Meaning |
|---|---|---|---|---|---|
| `merge_mode` | `"person"` | choice | `person`, `job` | set-up, runner, machine; from main | `person`: a person merges. `job`: the checks machine merges once protection is on. Set-up writes `job`. **If wrong:** `job` without `accounts.merger` makes the settings refused. Without branch protection the checks machine does not merge. |
| `approval_source` | `"review"` | choice | `review`, `records` | machine, page; from main | `review`: a GitHub review by an owner counts. `records`: only the owner's approval records count. Set-up writes `records`. **If wrong:** `records` with no `approval_store` makes the settings refused. |
| `approval_store` | `""` | text | text | machine, set-up; from main | The folder of the owner's approval records the machine reads. **If wrong:** Empty with `approval_source: records`: the settings are refused. `approve-local` refuses ("nowhere to write the record"). |
| `approval_applied` | `""` | text | text | machine; from main | The folder of the machine's ledger of records already acted on. Empty: `.factory/applied`. **If wrong:** The machine tracks the records it has acted on there. |
| `approval_sync` | `[]` | text or list | text or a list | machine; from main | A command (text or list) that copies approval records into `{store}`, which is a fresh empty folder the kit makes for each call (never the real store). The kit then takes in only whole records it does not already hold; one under the name of a held record is a copy of it (the name is the hash of the content) and is skipped: a record is written once and nothing from the cloud replaces it. It may run several times in one pass; a plain copy is enough (see the example below the table, with the setting's own value). Empty: none. **If wrong:** Records made elsewhere never arrive. A command that fails stops the pass for the cards that need a record, and says so. |
| `approval_public_key` | `""` | text | text | machine, page; from main | A file with the owner's public key. When set, every record must be signed with its private half. **If wrong:** A path that is not absolute, or not a file, refuses every record. With `checks_on: machine` and no key every record is refused. Unsigned records are ignored when a key is set; `approve-local` refuses. |
| `approve_url` | `""` | text | text | page | The https address the page's buttons post to. Empty: no buttons, and the page prints the command to copy. **If wrong:** A wrong address: the buttons do nothing. An address that is not https: no buttons at all. |
| `owner_approval` | `"every"` | choice | `every`, `risk` | runner, machine; from main | `every`: no build lands until an owner has approved its exact version; specs follow the risk table, and plans and lessons changes always need the owner. `risk`: builds follow the risk table too. **If wrong:** `risk` lets plain builds land on the checks and reviews alone. |
| `risk_labels` | (6 entries) | list | a list of text | runner, machine; from main | The labels that mark a card risky; each needs what `risk_policy` says for it. **If wrong:** A risky card without its label gets the plain route. |
| `risk_policy` | (18 entries) | object | an object | runner, machine; from main | What each risk kind needs (sub-keys below): `none`, `reviewer` (one review), `two` (two approving accounts with one review among them, or a check and a review from two model families) or `owner`. **If wrong:** Looser than intended: a risky change lands with less review. |
| `risk_paths` | (7 entries) | object | an object | runner, machine; from main | Globs on changed files to a risk kind. Labels only add review; nothing removes it. **If wrong:** A sensitive path not listed gets no extra review. |
| `hold_deadline_hours` | `72` | number | a number above zero | page, machine | How long an owner's `hold` record lasts; after that the item is listed again. **If wrong:** Too long: a hold is forgotten. Too short: it comes back before anyone acted. |

## Release

Staging after a landing, production on the owner's promote. The commands are the project's own and run in a clean checkout of the version.

| Setting | Default | Kind | Allowed | Read by | Meaning |
|---|---|---|---|---|---|
| `staging_cmd` | `""` | text or list | text or a list | release; from main | Runs after a landing, for that exact main version. A failure pauses further landings. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Empty: no staging is run, a version cannot be promoted to production, and `landed_unshown_max` does not apply. A command that fails pauses every landing. |
| `verify_cmd` | `""` | text or list | text or a list | release; from main | Proves a staging or production version works. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** A command that always passes hides a broken release. |
| `production_cmd` | `""` | text or list | text or a list | release; from main | Moves production, on the owner's promote for that exact version. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Wrong: production does not move, or moves wrongly. |
| `rollback_cmd` | `""` | text or list | text or a list | release; from main | Rolls back when verify fails after a recent release. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Empty: nothing rolls back, not even `prod`; the owner can only retry or hold. |
| `running_cmd` | `""` | text or list | text or a list | release; from main | Prints the running version (its sha), read back after a release. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Empty: the release cannot be read back. |
| `production_version_cmd` | `""` | text or list | text or a list | release; from main | Prints the version live in production (its sha), read before a rollback runs `rollback_cmd`: when it is not the version the kit last released, someone deployed by hand and the rollback is refused (hold is the only choice). A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Empty: no rollback runs by itself, and one the owner asks for (drop) runs only after the page says the live version could not be checked. |
| `new_home` | `false` | yes/no | true or false | release | The project was started in a new home by the fresh start: release is then asked for. Set-up writes it, in a folder that holds the record the making left, and says so; no one needs to set it by hand. **If wrong:** Off in a new home: nothing says that a merge sets nothing live until release is connected. |
| `release_none` | `false` | yes/no | true or false | release | The owner recorded "none: nothing goes live from here" for this project. Set-up in a new home with no release asks for it, and believes it only as the words typed at a terminal, recorded as the answer about a deploy is; an answers file or an agent cannot give it. **If wrong:** Off: a new home keeps saying that release is not connected. |
| `rollback_minutes` | `30` | number | a number above zero | release; from main | A failed release rolls back by itself only within this many minutes. **If wrong:** Too short: a late failure waits for the owner. |
| `release_timeout_minutes` | `30` | number | a number above zero | release; from main | How long a release command may run. **If wrong:** Too short: slow releases are cut off. |
| `release_readback_minutes` | `10` | number | a number above zero | release; from main | How long the machine waits for `running_cmd` to show the version just released, asking again at short intervals: a deploy that comes up slowly is not called failed, and is not deployed again. **If wrong:** Too short: a slow deploy is called failed. Too long: a release that never came up is said to have failed late. |
| `services` | `[]` | list | a list of objects | release, set-up; from main | The outside services: a list of objects (name, what it is for, environment, secret name, check command). **If wrong:** Only a value that is not an object is refused. An object with no `secret` is skipped silently. |
| `secret_cmd` | `""` | text or list | text or a list | release; from main | Prints a secret's value for a name, on the machine; `{name}` is replaced. The value goes only to that service's check or release step. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Empty while a service names a secret: every release step fails, and `doctor` says so. |
| `secret_cmd_env` | `[]` | list | a list of text | release; from main | Environment variable names the secret command may see. **If wrong:** Too few: it cannot read its store. |
| `infra_dir` | `"infra"` | text | text | set-up; from main | The folder of the project's infrastructure files (OpenTofu or Terraform). A card whose files are all under it is an infrastructure card, and a change that touches it carries the label `risk/infra` (the owner approves it) wherever you put the folder. **If wrong:** A folder that does not hold the infrastructure: nothing is read as one. |
| `infra_plan_cmd` | `""` | text or list | text or a list | set-up; from main | Makes the plan of an infrastructure change, on the separate checks machine only, with credentials that can only read. Empty: the kit makes no plan and the project's infrastructure is not managed by the kit. **If wrong:** Set without `checks_on` being `machine`, or without `infra_backend`: the settings are refused in words. |
| `infra_apply_cmd` | `""` | text or list | text or a list | set-up; from main | Applies exactly the plan the owner approved, on the separate checks machine only. The kit applies infrastructure once, at the step before staging, to the one account the command names; it does not apply it again at production: a project with a separate production account runs that through its own `production_cmd`. **If wrong:** Set without `infra_plan_cmd`: refused, for it applies only a saved plan; set without `staging_cmd`: refused, for the apply is a step of the release before staging. |
| `infra_drift_cmd` | `""` | text or list | text or a list | set-up; from main | Compares the real account with the code (a refresh-only plan), on the separate checks machine only. Empty: no drift is looked for. **If wrong:** A command that always prints no difference hides drift. |
| `infra_cost_cmd` | `""` | text or list | text or a list | set-up; from main | Prints what a plan will cost per month. Empty: the cost of every plan is unknown, which needs the owner. **If wrong:** A command that prints a low figure for everything hides a bill. |
| `infra_show_cmd` | `""` | text or list | text or a list | set-up; from main | The tool's own reading of the saved plan, printed as JSON (for example `tofu show -json` of the file `FACTORY_INFRA_PLAN` names), run behind the same wrapper as the plan command with `FACTORY_INFRA_PLAN` naming the binary plan. The words the owner approves come from this output, and the approval is bound to the hash of the binary plan, never to a file the change wrote. **If wrong:** Empty with a plan command set: refused, for the page could only repeat what the change says. A first word that is a path in the repository is refused, as for the plan and cost commands. |
| `infra_backend` | `""` | text | text | set-up; from main | The one place the infrastructure state lives, as `s3://bucket/key`, `gcs://bucket/key`, `azurerm://container/key`, `cloud://organization`, or the kind of backend alone for any other. A change that names another place is refused. **If wrong:** Empty with a plan command set: refused, so the state cannot move somewhere nobody chose. |
| `infra_spend_limit` | `0.0` | number | a number above zero, or zero | set-up; from main | The most a month of the infrastructure may cost, in the money of the account; a plan that would pass it is refused. Zero: no limit is set, and the page says so. **If wrong:** Too high: no protection against a bill. |
| `infra_drift_hours` | `24` | number | a number above zero | set-up; from main | How often the checks machine looks for drift. **If wrong:** Too long: a change made by hand outside the code lives unseen. |
| `infra_allowed_sources` | `[]` | list | a list of text | set-up; from main | The providers and the outside modules the infrastructure files may use. A provider is written as its source in `required_providers` (for example `hashicorp/random`), beside the two the kit names (`hashicorp/aws` and `cloudflare/cloudflare`); a module from outside the project is allowed when its registry namespace, or its git host and organisation, starts with an entry (for example `terraform-aws-modules` or `github.com/acme`). An allowed registry module needs one exact version and an allowed git module a full commit id (a tag or a branch is not a pin). A change that uses any other provider or outside module is refused, with the way to allow it said. **If wrong:** Too long a list: a provider nobody checked runs with the plan's credentials. |

## Adoption and cut-over

For a project that already has work and a process that lands it. See [HOW-IT-WORKS.md](HOW-IT-WORKS.md).

| Setting | Default | Kind | Allowed | Read by | Meaning |
|---|---|---|---|---|---|
| `project` | `"new"` | text | text | plan, runner, adopt; from main | `new` or `existing`. On an existing project a card counts if the queue opened it, the checks machine opened it for a failure, it is a plan card, `trusted_cards` names it, or (after the cut-over) a person with write access wrote it. **If wrong:** `existing` on a new project: cards the queue did not open are not counted. |
| `adoption` | `"enforce"` | choice | `""`, `observe`, `enforce` | runner, machine, adopt; from main | `observe`: the factory's gate reports beside the project's checks and blocks nothing. `enforce`, or empty (the same): it decides. **If wrong:** `observe` left on after the cut-over: nothing is blocked. |
| `trusted_cards` | `[]` | list | a list of whole numbers | adopt, machine; from main | Card numbers a person with write access marked as the factory's own. **If wrong:** A card that is not listed is not counted on an adopted project. |
| `lander` | `"factory"` | choice | `old`, `factory` | set-up, machine; from main | `old` or `factory`: who lands changes. While `old`, the machine hands approved changes to the old queue. **If wrong:** `protect` is refused while `old`; `factory` too early: two things land. |
| `old_queue_handover` | `false` | yes/no | true or false | machine; from main | Hand an approved change to the old queue by its label while the old process lands. **If wrong:** False while `lander` is `old`: approved changes are held. |
| `old_queue_label` | `""` | text | text | machine; from main | The old queue's label. **If wrong:** Empty: the cut-over has nothing to freeze. |
| `old_queue_workflow` | `""` | text | text | machine; from main | The old queue's workflow file name. **If wrong:** Empty: its last run cannot be checked. |
| `old_agent_accounts` | `[]` | list | a list of text | machine; from main | Logins of the old process's agents; their open changes are checked. **If wrong:** Not listed: their changes are not seen. |
| `cutover_deadline_minutes` | `120` | number | a number above zero | adopt | Changes held for the cut-over this long join the page's "held" items, the last of its first items. **If wrong:** Too long: held changes wait unseen. |
| `planning_docs` | `["README.md", "docs/**/*.md"]` | list | a list of text | adopt, machine; from main | The globs `factory adopt` reads as planning documents. **If wrong:** Documents outside them are not measured. |
| `must_keep_cmd` | `""` | text or list | text or a list | adopt | Prints the names of the tests that pass today, one per word. The output is recorded in the as-is facts; nothing reads it back. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Empty: no must-keep-working set is recorded. |
| `status_docs` | `[]` | list | a list of text | set-up, plan, machine; from main | The old status documents that may carry a one-line pointer to the page. **If wrong:** A document not listed gets no pointer. |
| `frozen_docs` | `[]` | list | a list of text | set-up, plan, machine; from main | Documents the factory never changes: they are never given the one-line pointer to the page (when they also match `status_docs`), and a plan that changes one is refused, naming the document, by `plan check`, `plan open`, the merge job's grade of a plan and the queue. A spec or a build that touches one is refused by the merge job as out of scope, naming the document. The list is read from main only, so a change cannot unfreeze its own document. **If wrong:** A document not listed here that matches `status_docs` gets the pointer, and a plan, a spec or a build may change it. |
| `timers_checked` | `[]` | list | a list of text | set-up, adopt | Entries `file name:blob id` (set-up and the cut-over print each one ready to copy) of timed workflows on main that the administrator has looked at and found do not merge or push. Set-up lists every timed workflow on main that it cannot show harmless on the administrator's list; a workflow is shown harmless only when its file has a `permissions:` block of its own that grants no write (but to issues or discussions), names no secret or token (but the job's own login), uses only read-only actions and runs only commands that check or report. The cut-over is not done while one is still on main and is neither gone, harmless nor listed here as the file stands on main now: a bare name never counts, and a file that has changed since it was listed is held again. A change to this setting is said first on the page: these timed workflows were checked by hand and do not merge or push. **If wrong:** An entry for a workflow that does merge or push lets the cut-over say it is done while that workflow keeps landing changes beside the factory; an entry left out keeps the cut-over waiting. |
| `rules_decision` | `""` | text | text | set-up | The file on main that records the owner's decision on an existing instruction file. Until it exists the kit writes only its own new files. **If wrong:** Empty: install never touches an existing instruction file. |
| `agent_surfaces` | `[]` | list | a list of text | set-up, machine; from main | The paths of the old instruction files, tool folders and hook folders that a project already had for its coding agents, as the look found them: a folder as one entry ending in `/` (set-up writes one for a tool folder that holds more than five hidden files), a file by its name. With `surface_choice` set to `hidden`, whatever a path here names, in any folder, is left out of every agent's work area (tested: a folder of data listed here is not in the area), the guard refuses the git commands that would bring it back, and an entry ending in `/` also covers the files the folder gains later; with `visible` an entry covers only the file it names. A project's own tests that read a hidden folder will not find it in an agent's area. **If wrong:** A path left out is not shown to the owner as something the kit's agents are kept from. |
| `surface_choice` | `""` | choice | `""`, `new-home`, `hidden`, `visible` | set-up, machine; from main | What the owner chose about those files: start in a new home, stay in place with them hidden from the kit's agents (not from the chat you open), or stay in place with them visible because the repository must stay. Empty: not yet chosen. **If wrong:** Empty on a project that has such files: the choice is still open. |
| `agent_deny` | `[]` | list | a list of text | set-up | The project's own additions to the kit's list of commands an agent does not run: a program, or a program and a verb. The kit's list always applies: for the cloud, cluster and deploy programs an agent may only read (the verbs are in [INFRA.md](INFRA.md)), publishing and remote shells are refused, and an agent starts no other model tool. **If wrong:** A command left out is refused only if the kit's list names it. |
| `deploy_handling` | `""` | text | text | set-up | How the project handles a merge that builds or goes live by itself, in the owner's words. Empty: not recorded. **If wrong:** Empty on a project whose merges go live: nothing says how that is handled. |
| `deploy_goes_live` | `""` | choice | `""`, `yes`, `no`, `unsure` | set-up | Whether a merge to the main branch builds or goes live by itself, as the owner answered. `unsure` counts as `yes`. Empty: not asked. A `no` is believed only where a look at the files finds nothing that can put the project live, or where the owner typed it at a terminal and it is on record under their mark for the workflows, scripts and release settings as they are now. Outside set-up and `doctor`, the files are read from this computer's copy of the origin, which a program that writes the project's git folder can alter; set-up and `doctor` fetch first. **If wrong:** `no` on a project whose merges go live: the kit lands work with nothing guarding the deploy. |
| `deploy_goes_live_by` | `""` | choice | `""`, `owner`, `file`, `scan` | set-up | Who is said to have given that answer: `owner` (typed at the keyboard), `file` (an answers file) or `scan` (the look found no signs of a deploy). It is kept as said and never believed: the check reads the files and the owner's record. **If wrong:** nothing; a `no` with this line set is still refused where a workflow can deploy and no record stands. |
| `destructive_reach` | `""` | choice | `""`, `yes`, `no`, `unsure` | set-up | Whether the project's tools can change a cloud or a server. `unsure` counts as `yes`. Empty: not asked. **If wrong:** `no` on a project that can reach a cloud: a tool with no guard of its own is let through. |
| `signin_dirs` | `{}` | object | an object | set-up | The folder holding the sign-in of the tool each side runs, as `primary` and `secondary` keys with a folder as text. Empty: the tool's usual folder. **If wrong:** A side named that is neither `primary` nor `secondary`, or with no folder, is refused. |
| `personal_repo` | `false` | yes/no | true or false | set-up | Whether the repository is on a person's own account and not an organisation's. GitHub takes push restrictions only for an organisation's repository, so on a personal one the protection names nobody who may push and the closing steps say to invite the kit's accounts as collaborators. **If wrong:** `true` on an organisation's repository: nobody is restricted to the merge account; `false` on a personal one: GitHub refuses the protection. |
| `proof_sample_files` | `10` | whole number | a whole number above zero | set-up | The most source files the proof that the tests notice a fault breaks, one at a time. The files are spread evenly over the sorted list, so the same project gives the same sample. **If wrong:** Too high: set-up takes long, one test run for each file; too low: a thin suite may pass on a lucky sample. |
| `proof_notice_percent` | `25` | whole number | a whole number above zero | set-up | The smallest share, in a hundred, of the files broken one at a time in which the tests must notice a fault. This is what a thin suite means in numbers: with the files of `proof_sample_files` broken, fewer than `25` in a hundred of them noticed a fault. The proof then fails with a sentence the owner can act on (add tests, or name the gate in `gates_unproven_ok`). **If wrong:** Too low: a suite that notices almost nothing is accepted; too high: a suite that tests only the parts that matter is refused. |
| `project_required_checks` | `[]` | list | a list of text | set-up | The names of the checks the project's own branch protection already requires, besides the kit's. **If wrong:** A name left out is not required by the cut-over. |
| `kit_setup` | `""` | text | text | set-up | The stamp that set-up writes into its own settings file. Empty: the file was not written by this kit's set-up. **If wrong:** Empty on a file the kit wrote: it is read as another tool's file. |
| `fresh_old_files` | `200` | whole number | a whole number above zero | set-up | The most files an old way of working may hold for the project to stay in place. **If wrong:** Too high: a large old way is kept in place; too low: a small one is moved. |
| `fresh_duties` | `[]` | list | a list of text | set-up, machine; from main | The duties of staying in place that `factory fresh --yes` put here, and `old_tests` that set-up puts when the project's own tests read the older install's settings (the status page shows it until the tests are retired or updated and the entry is taken out): each is one of the kit's own duty names, with the name of a file after a colon where a duty names one. The status page and the printed lines say them in the kit's own words and never as free text; a name the kit does not know is shown as an entry it does not know. **If wrong:** A duty left out is one nobody is told about; the settings pull request is the owner's to read. |
| `fresh_old_bytes` | `5000000` | whole number | a whole number above zero | set-up | The most bytes an old way of working may hold for the project to stay in place. **If wrong:** As for `fresh_old_files`. |
| `real_understood` | `false` | yes/no | true or false | set-up | The owner's own typed yes to "I understand this has not run for real", asked by set-up when the mode is real, once for a project: the yes is kept in its settings, and a settings file copied from another project that holds it skips the question. Set-up asks it in the owner's own words only: an answers file cannot give it, and a no keeps the mode practice. **If wrong:** true without the owner's yes only says that the warning was shown and answered; the kit decides nothing from it. |
| `chat_family` | `""` | choice | `""`, `claude`, `codex` | set-up | The tool the chat that drives set-up says it is. It is stated by the chat and never measured. It tells the kit which family wrote the plan, so that the plan's critique and check are not run by that same family unless the owner allowed one family on both sides. **If wrong:** the wrong tool named: the check refuses the wrong family, or lets one family judge its own plan. |
| `keep_file_lines` | `40` | whole number | a whole number above zero | set-up | The most lines of an old instruction file that set-up looks through for single lines that look like plain style rules to offer you; every old file is hidden from the factory's agents whatever its length, and a line is carried over only on your typed yes. **If wrong:** Too high: set-up offers you lines of a long file; too low: a short note's lines are not offered. |
| `chat_max_instruction_files` | `3` | whole number | a whole number above zero | set-up | The most instruction files a chat's folder, and the folders above it, may load before the computer check refuses to go on. **If wrong:** Too high: a chat that is steered by many old files is let through; too low: a normal folder is refused. |
| `chat_max_hooks` | `0` | whole number | a whole number above zero, or zero | set-up | The most hook folders a chat's folder, and the folders above it, may load before the computer check refuses to go on. **If wrong:** As for `chat_max_instruction_files`. |
| `chat_max_allow_rules` | `20` | whole number | a whole number above zero | set-up | The most allow rules a chat's folder, and the folders above it, may load before the computer check refuses to go on. **If wrong:** As for `chat_max_instruction_files`. |
| `look_files` | `20000` | whole number | a whole number above zero | set-up | The most script and build files the look at a project's scripts reads (the files git lists as tracked or not ignored: a folder the project's ignore file keeps out is not read). **If wrong:** Too low, and a project with many scripts is "incomplete": no script, target or recipe is run by name until it is raised or generated folders are put in the ignore file. Raising it weakens nothing and costs time. |
| `look_bytes` | `40000000` | whole number | a whole number above zero | set-up | The most bytes the look at a project's scripts reads. **If wrong:** As for `look_files`. |
| `look_seconds` | `10` | number | a number above zero | set-up | The most seconds the look at a project's scripts takes at each launch of an agent. **If wrong:** As for `look_files`. |
| `tracked_look_seconds` | `300` | number | a number above zero | set-up | The most seconds set-up's look for secrets in the files your project tracks takes. At the limit it stops and says how many files it never opened. **If wrong:** Too low, and a large project has files nobody read: set-up says so and does not call the project clean. Raising it weakens nothing and costs time. |
| `tracked_look_bytes` | `5000000` | whole number | a whole number above zero | set-up | The largest tracked file that look reads. A larger file, and a file that is not text, is counted and named in set-up's sentence, not read. **If wrong:** As for `tracked_look_seconds`. |
| `deploy_files_ok` | `[]` | list | a list of text | set-up | Files of the project (a path from the project folder, each) the owner says only test or are harmless, such as a test helper that mentions a release word: the look does not name them by what they hold, so `npm test`, `make test` and the script that runs the helper run. What a listed file runs is still followed: one that runs a script holding a release command is named, and so is whoever runs it. A path that is a link, sits behind one, leaves the project or was not read is ignored. Adding a path lowers a guard: it is said as such when the owner is asked about the change. **If wrong:** A file listed that does hold a release command lets an agent run it by name. A file left out is refused by name, with its own sentence naming the file and this setting. |
| `agent_scripts_ok` | `[]` | list | a list of text | set-up | Package scripts (a plain name each, such as `db:migrate`) an agent may run by name beside the project's checks. An agent runs by name (`npm run X`, `yarn X`, `pnpm X`, `bun run X`, `npm test`) only the scripts the project's checks call, the steps of a workflow that runs on pull requests, and the plain `lint`, `typecheck`, `format:check`, `test*` and `build` scripts (each only while its text, and what it calls, holds no release word; `agent_scripts_no` strikes one) (`test_cmd`, `fast_check_cmd`, `format_cmd`, each gate's `cmd` and `setup_cmd`, `grade_setup_cmd`, and whatever those scripts call in turn with their pre and post steps) and the ones the task's plan names (`scripts` in `docs/tasks/<id>/task.json`, read from `main`); every other script is refused with a sentence that says so and names this setting, because what a script does cannot be read reliably from a project's code. A name listed here does not lift a script that holds a release command (`deploy_files_ok` is for that) or one the list of commands an agent does not run refuses. Adding a name lowers a guard: it is said as such when the owner is asked about the change. **If wrong:** A script listed that acts on a database or a server lets an agent run it. A script left out is refused by name; the agent runs the tool directly. |
| `agent_scripts_no` | `[]` | list | a list of text | set-up | Package scripts (a plain name each, such as `build`) an agent never runs by name, though the project's checks, a pull request workflow or their plain names would let them in. Set-up proposes the scripts an agent runs by name in one question, and what the owner strikes is written here. Striking one raises a guard and costs nothing else; the agent runs the tool directly. **If wrong:** A script struck that the checks need makes the agent run the tool itself. A name left out lets an agent run the script. |
| `plan_requirements_max` | `150` | whole number | a whole number above zero | set-up | The most requirements one document may make when an old plan is read in; a document that would make more is read as a status record. **If wrong:** Too low: a real plan is refused; too high: a status record is taken as a plan. |

## Plan, cards and limits

How the plan is checked, how many cards run, and when a card goes to a person.

| Setting | Default | Kind | Allowed | Read by | Meaning |
|---|---|---|---|---|---|
| `plan_paths` | (4 entries) | list | a list of text | plan, machine; from main | The only paths a plan pull request may change: `docs/plan/**`, `docs/program/PRD.md` the hand-overs of conversations, `docs/conversations/**`, and the read-only copy of an old plan, `docs/history/old-plan/**`, which is scanned like the rest. **If wrong:** A plan change that touches other files is refused. |
| `wave_dir` | `"docs/plan"` | text | text | plan, queue; from main | Where the approved wave files are on main, one JSON file per wave. **If wrong:** The queue finds no wave and opens nothing. |
| `wave_size` | `5` | whole number | a whole number above zero | plan, machine; from main | The most tasks one wave file may hold (`plan check`). **If wrong:** Too large: a wave is too big to review. |
| `task_lines_max` | `400` | whole number | a whole number above zero | plan, machine; from main | The most changed lines one task may be sized at. **If wrong:** A task over it is refused by `plan check`. |
| `spec_design` | `"on"` | choice | `on`, `off` | machine; from main | Whether the design part of a task's contract is required and judged: required when the task changes files that exist on `main`, judged by form and length whenever it is there. `off` does not look. **If wrong:** `off` lets a design part land badly formed or too long, or a spec land without one, and the builder then works without the list of what the task touches. |
| `design_lines` | `10` | whole number | a whole number above zero | machine; from main | The most names one list of a contract's design part holds; the whole part holds four times as many. **If wrong:** Too low: a task that touches much is refused. Too high: a spec grows long, where an agent drifts. |
| `map` | `"auto"` | choice | `auto`, `on`, `off` | plan, machine; from main | The code map (`scripts/codemap/`) that `plan check` holds each task's paths against, and that the merge job holds a spec's manifest paths, and the names its design part cites under Changes and Follows, against when it grades the spec: `on`, `off` or `auto` (on for an adopted project, and for a new one once main holds source code the reader reads (a README, a Dockerfile or shell scripts alone do not count), so a later wave is held against what an earlier wave built). **If wrong:** With `off`, a spec may cite code that is not there. With `on`, or with `auto` on an adopted project, a map that cannot be built, or that cannot answer for a task, is a problem of its own: `plan check` refuses the plan (it fails closed, exit 1); with `auto` on a new project the check does not use the map until main holds source code and the reader can answer, and a path that names no file is accepted then. Any other text (`On`, `yes`, `true`) is refused as a wrong setting, never read as off. |
| `analysis` | `"off"` | choice | `off`, `on` | set-up, runner; from main | Whether a model writes a description of the project's code (`scripts/analysis/`), checked by quoted lines and by a second model, and given to planners and builders as orientation (never as evidence). `off` is the default: set-up asks, and pressing Enter means none. **If wrong:** With `off` nothing is written and what planners and builders are told is exactly what it was without the analysis. With `on` the writing costs model runs, counted against `analysis_runs_per_day`; an analysis the code has moved past is shown as stale, never as fresh. |
| `analysis_runs_per_day` | `40` | whole number | a whole number above zero | set-up; from main | The most model runs the analysis may start in a day, the checker's runs counted with the writer's. **If wrong:** Too low and the analysis covers the code slowly (the report says how many areas wait); too high and it uses more of the subscription's allowance than intended. |
| `analysis_paragraphs_per_landing` | `10` | whole number | a whole number above zero | set-up; from main | The most paragraphs the analysis rewrites after one landing; the rest wait and are shown as stale. **If wrong:** Too low and the description of a busy area lags behind its code; too high and one landing starts many runs. |
| `map_task_lines` | `20000` | whole number | a whole number above zero | plan, machine; from main | The most lines of code (documents and data do not count) one task may cover. Measured on one large project with no history: on its second run the default refused about one real unit of work in fifteen, and nearly every whole subsystem. Measure it again on a second project. **If wrong:** Too low: a normal task is refused as too wide. Too high: a task too wide for one builder is only noted. |
| `task_areas_max` | `3` | whole number | a whole number above zero | plan, machine; from main | The most areas of the code one task may name. A task over it is refused with the areas counted, and told to cut by area. **If wrong:** Too low: a change that really crosses areas must be cut in pieces that cannot land alone. Too high: a card is too wide for one reviewer to hold. |
| `task_size_ratio` | `10` | whole number | a whole number above zero | plan, machine; from main | A task whose paths name more lines of code than this many times the size it states, and more than a floor of a couple of thousand lines, is refused, naming the largest path: it says it changes little and names a great deal. **If wrong:** Too low: a small edit in a large file is refused. Too high: a task that understates its work is let through. |
| `map_prompt_lines` | `120` | whole number | a whole number above zero | runner | The most lines of the code map a spec writer's, re-cut's or builder's prompt carries for its task; the rest is cut with a notice. **If wrong:** Too low: the agent sees little of its area. Too high: the prompt grows. |
| `plan_rounds_notice` | `6` | whole number | a whole number above zero | runner | Checked rounds on one plan before the owner is offered the plain choice. **If wrong:** Too high: a plan loops with the checker for long. |
| `sort_cards` | `false` | yes/no | true or false | runner | True: a card the queue did not open is sorted once into one of five kinds. **If wrong:** False: unplanned cards are not sorted. |
| `small_files_max` | `3` | whole number | a whole number above zero | runner | A small change names at most this many files; a larger one is sorted again as a change. **If wrong:** Too high: large work takes the light route. |
| `kit_paths` | `[]` | list | a list of text | set-up, machine; from main | Where the kit lives in this repository; behaviour and fix tasks may not change it, and `protect` owns them. **If wrong:** Empty: the kit's own folders are unprotected. |
| `lessons_max_lines` | `100` | whole number | a whole number above zero | learn, machine; from main | The most lines the lessons file may hold. **If wrong:** A lessons change over it is refused. |
| `lessons_remove_after` | `5` | whole number | a whole number above zero | learn | A lesson shown this many times that never matched is proposed for removal. **If wrong:** Too low: good lessons are dropped. |
| `propose_lessons` | `true` | yes/no | true or false | runner | True: the runner opens a lessons pull request when one miss was seen on two cards, removals included. **If wrong:** False: no lessons pull request is opened; `factory learn` only prints or writes a proposal. |
| `parallel` | `2` | whole number | a whole number above zero | runner, queue | The most cards worked at the same time, each in its own worktree: the runner starts more agents while cards wait, up to this number, and fewer when the computer's free memory or a usage limit says so. **If wrong:** Too high for the machine: the budget holds the rest back and `status` says why. |
| `agents_least` | `1` | whole number | a whole number above zero | runner | The fewest agents at once. It is the number used when the computer's free memory cannot be read, and the number one model family runs while it has hit its usage limit lately (the last hour) and no run of it has worked since. **If wrong:** Too high: a family that hit its limit keeps trying with that many agents. |
| `review_reserve` | `1` | whole number | a whole number above zero | runner | Slots only a reviewer may take while cards wait for a review, so builders never starve the reviews. It never takes the last slot from builders. **If wrong:** Too low: reviews can wait behind builders. |
| `build_pause_reviews` | `3` | whole number | a whole number above zero | runner | No new build starts while this many cards wait for a review: finishing comes before starting. Reviews and cards already building go on. **If wrong:** Too low: builds stop for a single waiting review. |
| `max_failures` | `3` | whole number | a whole number above zero | runner | Attempts per side of a card before it goes to a person. **If wrong:** Too high: a failing card burns effort. |
| `circle_cards` | `3` | whole number | a whole number above zero | runner | The same failure on this many cards within `circle_hours` holds new builds and opens one repair card. Running cards go on. **If wrong:** Too low: two honest failures hold the whole team; too high: a shared cause costs every card an attempt first. |
| `circle_hours` | `6` | number | a number above zero | runner | How long a failure stays counted for `circle_cards`, and so how long after the last sighting the hold lasts. **If wrong:** Too short: a slow team never sees the same failure twice; too long: a fixed cause keeps holding builds. |
| `max_review_rounds` | `3` | whole number | a whole number above zero | runner | Review rounds per card before it goes to a person. **If wrong:** Too high: a card circles between reviewer and builder. |
| `wait_patterns` | (5 entries) | object | an object | runner | A failure that is not the task's fault: a name to a case-blind regular expression on the agent's output. A match is a wait, not an attempt. **If wrong:** A pattern that is too broad hides real failures as waits. |
| `side_waits` | `["usage limit", "not signed in"]` | list | a list of text | runner | Names of `wait_patterns` that hold every card on that model side, not only the card that hit it. **If wrong:** A name that is not in `wait_patterns` is refused. |
| `network_waits` | `["network unreachable", "connection lost"]` | list | a list of text | runner | Names of `wait_patterns` that are ambiguous (a task about network code prints the same words). **If wrong:** A name that is not in `wait_patterns` is refused. |
| `network_wait_max` | `3` | whole number | a whole number above zero | runner | After this many such waits in a row on one card, the next counts as an attempt. **If wrong:** Too high: a real failure waits forever. |
| `wait_retry_minutes` | `30` | number | a number above zero | runner | How long a named wait is left before it is tried again. **If wrong:** Too short: a quota wait is hammered. |
| `wait_deadline_minutes` | `720` | number | a number above zero | runner | Past this since the first wait the card goes to a person. **If wrong:** Too long: a card waits for hours before anyone is told. |
| `owner_items_max` | `5` | whole number | a whole number above zero | queue | With this many items waiting for the owner the queue opens nothing more. **If wrong:** Too high: the owner is buried. |
| `inbox_stale_hours` | `24` | number | a number above zero | page | An item in the inbox that nobody has dealt with for this many hours is a roadblock at the top of the page. **If wrong:** Too high: an unanswered item waits unseen. |
| `landed_unshown_max` | `3` | whole number | a whole number above zero | queue | With `staging_cmd` set, the queue opens nothing while more tasks than this are landed and not yet shown working. **If wrong:** Too high: work lands faster than anyone can see it. |
| `agent_area` | `"auto"` | choice | `auto`, `sparse`, `full` | runner | What an agent's work area holds. `auto`: the whole project, unless one whole area is above `agent_budget.disk_mb` or half the free disk; then the task's own paths, the files at the root and in the folders above them, and the plan (a review also the files the change touches). `sparse` always; `full` always (disk-checked and said like any). A task whose manifest says `"full_area": true` gets the whole project. The plan checker always gets the plan's files alone, and its area is removed when its run ends. **If wrong:** Too narrow: a build misses a file outside the task's paths; set `full`, or `full_area` in that task. |
| `agent_budget` | `{}` | object | an object | runner | The memory, CPUs and disk each agent gets (sub-keys below), and the reserve the machine keeps. **If wrong:** A resource set to `0` is refused (only the `host_*` keys take `0`). Too high: fewer agents run at once. |
| `fragments` | (4 entries) | object | an object | upkeep | The change-note routes: the folder each pull request adds its own file to, the file a release folds them into, and the shared files no pull request may edit. **If wrong:** A pull request that edits a shared file is refused by `fragments check`. |
| `runner_interval_seconds` | `300` | number | a number above zero | runner, page | `factory run`: the wait between passes. Two of them quiet and the page says so. **If wrong:** The page calls the runner quiet after twice this value: too short makes a long pass look quiet, too long notices a dead runner late. |
| `machine_interval_seconds` | `60` | number | a number above zero | machine | `machine --loop`: the wait between passes. **If wrong:** Too long: landing is slow. |
| `machine_idle_minutes` | `15` | number | a number above zero | machine | Quiet this long and `machine --loop` exits. **If wrong:** Too short: the loop exits between cards. |
| `machine_wake_minutes` | `60` | number | a number above zero | page | How often the checks machine is expected to run. The page calls the checks machine quiet after twice this, and only with `checks_on: machine` or `merge_mode: job`. The kit sets no timer from it. **If wrong:** A wrong value makes the page call the checks machine late at the wrong time. |

## Page and summary

What the owner sees.

| Setting | Default | Kind | Allowed | Read by | Meaning |
|---|---|---|---|---|---|
| `page_issue` | `0` | whole number | a whole number above zero, or zero | set-up, page | The issue the status page is written to. Set-up fills it. **If wrong:** Zero: no page. The page step reads the number from `main` only; a re-run of set-up finds its own page issue by label, title and login. |
| `page_address` | `""` | text | text | set-up, page | The address of the page, given in the daily summary. **If wrong:** Empty: the summary says no address is set. |
| `page_dir` | `""` | text | text | page | A folder the page's two files (`page.json`, `index.html`) are also written into, by whoever posts the page: the checks machine, or the runner when `checks_on` is not `machine`. **If wrong:** Empty: the files are written only by `page --out`. |
| `summary_cmd` | `""` | text or list | text or a list | page, runner, machine | The command that sends the daily summary; it reads the text on its input. Empty: none is sent. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** Empty: nothing is sent. Failing: `summary` refuses. |
| `ask_label` | `""` | text | text | page | Open issues with this label are listed as the owner's pending asks. **If wrong:** Empty: no asks are listed. |
| `spec_files` | `[]` | list | a list of text | page | Paths on main whose freshness `health --post` reports against the last product change. **If wrong:** Empty: no freshness is reported. |
| `progress_cmd` | `""` | text or list | text or a list | page | Prints `<done> <total>` for `health --post`. Default: counts cards. A local process it starts that stays in its process group ends when it returns (see the section Commands the kit runs for the project). **If wrong:** A wrong output: the progress line is wrong. |
| `progress_label` | `""` | text | text | page | The name shown for that progress. **If wrong:** Empty: the label shows the word `progress_cmd`. |

## The guard and the container

What keeps an agent from the owner's sign-in and approvals. See [THREAT_MODEL.md](../THREAT_MODEL.md).

| Setting | Default | Kind | Allowed | Read by | Meaning |
|---|---|---|---|---|---|
| `mode` | `""` | choice | `""`, `practice`, `real` | set-up, guard, machine | `practice` or `real`. In `real` every agent must run in the sandbox; the runner starts none without it. Empty: not chosen; `doctor` asks. **If wrong:** `real` with no working sandbox: no agent starts. `practice` on real work: the guard does not stop a program an agent writes. |
| `sandbox` | `{}` | object | an object | guard, set-up | The container the agents run in (sub-keys below). Empty means `runtime: none`. **If wrong:** A runtime that does not work: `doctor` refuses in `real`. |
| `relay` | `false` | yes/no | true or false | runner, guard | On (and always with a sandbox runtime), an agent holds no GitHub token: it reaches GitHub through a socket the runner stamps with its card and role. With `sandbox.model_access: signin` (the default) the container holds a copy of its own tool's sign-in and model calls go through the proxy to that tool's service, not through the relay. With `sandbox.model_access: relay` the relay also makes the model calls, with the runner's `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` (metered), and the container holds no sign-in. **If wrong:** Off: the agent holds its role's token. Without a container the relay is not a boundary, on or off. |
| `relay_providers` | `{}` | object | an object | guard | Model providers the relay may forward to. `anthropic` and `openai` are always built in; this adds to them or overrides them. **If wrong:** A provider that is neither built in nor listed cannot be reached. |
| `agent_env` | `[]` | list | a list of text | guard, runner | Extra environment variable names an agent may see. Names starting `FACTORY_` are never passed, nor are service secret names, nor any name that looks secret in any letter case (a word such as token, key, secret, password, pass, pat, auth or dsn) or whose value is an address with a sign-in in it: a name pattern is a net, not a boundary, so give an agent a variable that holds a secret only through the relay. This holds for every agent, on an infra card too. **If wrong:** Without the relay, a key name here makes the agent bill an API key instead of the signed-in tool. |
| `hook_mode` | `"enforce"` | choice | `enforce`, `observe` | runner | `enforce`, or `observe`: every call runs and what the hook would block is recorded; nothing counts, parks or halts. **If wrong:** `observe` left on: nothing is blocked. |
| `hook_rules` | `{}` | object | an object | runner | Maps a hook rule name to `halt`, `block` or `observe`, in either mode. **If wrong:** An unknown rule name is refused. |
| `classifier_cmd` | `[]` | text or list | text or a list | guard | A command that judges each tool call from `{"tool_name", "tool_input"}` and prints `allow` or `block`. Empty: the built-in rules. Errors and timeouts block. **If wrong:** Give it as a list: text makes every call blocked. A broken command blocks every call. |
| `classifier_timeout_seconds` | `10` | number | a number above zero | guard | How long the classifier may take. **If wrong:** Too short: calls are blocked. |
| `monitor_cmd` | `[]` | text or list | text or a list | guard | A command that reads `{"source", "text"}` and prints `ok` or `flag <reason>`; errors count as flags. **If wrong:** Give it as a list: text flags everything. A broken command flags everything. |
| `monitor_timeout_seconds` | `30` | number | a number above zero | guard | How long the monitor may take. **If wrong:** Too short: text is flagged. |
| `alert_issue` | `0` | whole number | a whole number above zero, or zero | guard | The issue where monitor flags are posted, one comment per run. Zero: records only. **If wrong:** Zero: flags are only in the records. |
| `records_dir` | `""` | text | text | guard | Where the runner keeps the hash-chained run records. Empty: `.factory/records`. Choose a folder outside the repository. **If wrong:** Inside an agent's reach: the records can be read. |

## Commands the kit runs for the project

A command the kit runs for the project (`staging_cmd`, `verify_cmd`, `production_cmd`, `rollback_cmd`, `running_cmd`,
`test_cmd`, `fast_check_cmd`, `grade_setup_cmd`, the commands of a gate, `hidden_sync_cmd`, `summary_cmd`, `progress_cmd`,
`secret_cmd` and `must_keep_cmd`) runs as the leader of a process group of its own, and the whole group is ended when the
command returns, however it is left (a time limit, an error, a stop signal). So a background process the command leaves
in that group is stopped. A process that leaves the group (`setsid`, a daemon that detaches itself) is not, and the call does not wait for it: the
command's output is kept in files that end with the call, but such a process that still holds one of them may go on
writing to it, and that disk is freed only when the process ends. A process
that has to outlive the command belongs to a service manager, to a container runtime or to a pack's server recipe, which
the kit starts and stops by name.

**A deploy command is not a test of a change.** `staging_cmd`, `verify_cmd`, `production_cmd`, `rollback_cmd` and
`running_cmd` run in a clean checkout of the exact main version, with the environment's allowed names, the two names
`FACTORY_RELEASE_SHA` and `FACTORY_RELEASE_ENV` and the secrets of that environment's services only. They run with no
set-up command, no container wrapper and no test servers, under the time limit `release_timeout_minutes`, and a retry
runs exactly like the first run.

**An `approval_sync` command.** The kit runs it as often as a pass needs records, giving it a fresh empty folder as `{store}`
each time, so a plain copy is right and a project's existing command of the old form (the cloud folder, then `{store}`
as its two arguments, copy into the second) keeps working unchanged. The setting holds the script and its two arguments:

```
approval_sync: ["/path/pull.sh", "/path/cloud-folder", "{store}"]
```

and the script, called with the cloud folder and `{store}`, holds (it exits well when the cloud folder is still empty,
as it is on the first day):

```
for f in "$1"/*.json; do [ -e "$f" ] || continue; cp "$f" "$2"/; done
```

The kit takes in only files that are whole records it does not hold already, as read-only files (and, with
`approval_public_key`, only those signed by that key), a limited number of new ones in one go (the rest wait for the next pass); a file that is cut short, a link, a
hidden file or one larger than any record is left out, and the page says when records were left out or wait. The command cannot
overwrite a record in the store, because it is never given the store. A text value runs through the shell (write `{store}` bare in it: the kit quotes it for the shell itself, and a quoted one is refused with a sentence); a list runs
as it is written. In a machine pass the command runs once, however many cards need records. A file the kit rejected is remembered by its
content in the store folder (a hidden file, never a record) and not judged again until it changes.

**Set-up proves the test command on the owner's own computer.** It runs the commands as the grade runs a command: the same
environment names (`gate_env`), the same set-up commands (`grade_setup_cmd` and each gate's `setup_cmd`) and the quick check (`fast_check_cmd`), the servers
of `gate_servers` and of each gate's own, as the grade starts them (never those of `agent_servers`, which the grade does
not start), and the same time limit. It does not use a container wrapper,
which does not exist yet at set-up, nor the grade's own home folder.

## The settings that hold an object

These are the sub-keys of the settings above that hold an object. A key not listed here is ignored (or refused where the setting says so).

### `accounts`

| Key | Default | Meaning |
|---|---|---|
| `accounts.builder` | `""` | Writes specs and builds; opens the pull requests. |
| `accounts.reviewer` | `""` | Posts the building side's checks of a spec, a build and a plan, and the planning side's reviews of a spec and of a risky build. It is a GitHub login (the reviewing account); `jobs.reviewer` below is a model job, the planning side's review of a risky build. |
| `accounts.reviewer2` | `""` | The second reviewer. Optional when a check and a review come from two model families; with neither, every risky card is refused. |
| `accounts.merger` | `""` | The account that lands work (the machine and the merge job). Needed for `merge_mode: job`, `checks_on: machine` or a `staging_cmd`. |
| `accounts.runner` | `""` | The account the runner reads cards as. Empty: your own `gh` login. Real mode refuses your own login. |

### `tokens`

| Key | Default | Meaning |
|---|---|---|
| `tokens.runner` | `""` | Empty: your own `gh` login. |
| `tokens.builder` | `"FACTORY_BUILDER_TOKEN"` | The variable that holds the builder's token. |
| `tokens.reviewer` | `"FACTORY_REVIEWER_TOKEN"` | The variable that holds the reviewer's token. |
| `tokens.reviewer2` | `"FACTORY_REVIEWER2_TOKEN"` | The variable that holds the second reviewer's token. |
| `tokens.merger` | `"FACTORY_MERGE_TOKEN"` | The variable that holds the merge token. Keep it out of any agent's terminal. |

### `models`

| Key | Default | Meaning |
|---|---|---|
| `models.primary` | `{"family": "gpt", "command": ["codex", "exec", "-"]}` | Approves specs and reviews code. `family` names the model family; `command` is the tool and its arguments. The default is `{"command": ["codex", "exec", "-"], "family": "gpt"}`. It may also name `providers` (a list): the model providers the relay signs for this side's runs; without it, the tool's own (`anthropic` for Claude Code, `openai` for Codex). The list is the owner's to write: it can give a run any provider. |
| `models.secondary` | (2 entries) | Writes specs and builds, and checks. Same keys. The default is `{"command": ["claude", "-p", "--output-format", "json"], "family": "claude"}` (Claude Code). It may also name `providers` (a list): the model providers the relay signs for this side's runs; without it, the tool's own (`anthropic` for Claude Code, `openai` for Codex). The list is the owner's to write: it can give a run any provider. |

### `jobs`

| Key | Default | Meaning |
|---|---|---|
| `jobs.spec_writer` | `{"side": "secondary", "model": ""}` | The job that writes the spec pull request. |
| `jobs.checker` | `{"side": "secondary", "model": ""}` | The job that checks a spec or a build as the reviewer account. |
| `jobs.builder` | `{"side": "secondary", "model": ""}` | The job that builds a plain task. |
| `jobs.risky_builder` | `{"side": "secondary", "model": ""}` | The job that builds a risky task. |
| `jobs.planner` | `{"side": "primary", "model": ""}` | The job that plans and re-cuts. |
| `jobs.reviewer` | `{"side": "primary", "model": ""}` | The job that reviews a risky build: the planning side's review. It is a model job, not a login; `accounts.reviewer` above is the reviewing account. |

### `risk_policy`

Each risk kind needs `none`, `reviewer` (one review), `two` (two approving accounts with one review among them, or a check and a review from two model families) or `owner`.

| Key | Default | Meaning |
|---|---|---|
| `risk_policy.none` | `"reviewer"` | Every code change that carries no other kind: one review on its exact head. |
| `risk_policy.docs` | `"none"` | A documents-only change. |
| `risk_policy.test` | `"none"` | A tests-only change. |
| `risk_policy.spec` | `"reviewer"` | A spec pull request. |
| `risk_policy.ui` | `"reviewer"` | A change to the interface people use. |
| `risk_policy.security` | `"two"` | A change touching security. |
| `risk_policy.access` | `"two"` | A change to who may do what. |
| `risk_policy.database` | `"two"` | A change to the database, such as a migration. |
| `risk_policy.tenant` | `"two"` | A change touching one customer's data. |
| `risk_policy.ci` | `"two"` | A change to the project's own CI. |
| `risk_policy.plan` | `"reviewer"` | A plan pull request. |
| `risk_policy.lessons` | `"reviewer"` | A lessons pull request. |
| `risk_policy.partner` | `"owner"` | A change facing a partner. |
| `risk_policy.spend` | `"owner"` | A change that spends money. |
| `risk_policy.install` | `"owner"` | A change to what is installed. |
| `risk_policy.seats` | `"owner"` | A change to paid seats. |
| `risk_policy.credentials` | `"owner"` | A change touching credentials. |
| `risk_policy.infra` | `"owner"` | A change to the infrastructure of production: the owner approves it. |

### `risk_paths`

A changed file that matches the glob gets that risk kind.

| Key | Default | Meaning |
|---|---|---|
| `risk_paths.**/migrations/**` | `"database"` | Matching files are `database` risk. |
| `risk_paths.**/auth/**` | `"security"` | Matching files are `security` risk. |
| `risk_paths..github/**` | `"security"` | Matching files are `security` risk. |
| `risk_paths..factory/**` | `"security"` | Matching files are `security` risk. |
| `risk_paths.**/CODEOWNERS` | `"security"` | Matching files are `security` risk (the root, `docs/` and `.github/` ones GitHub reads). |
| `risk_paths.**/install*` | `"security"` | Matching files are `security` risk. |
| `risk_paths.**/settings*` | `"security"` | Matching files are `security` risk. |

### `fragments`

| Key | Default | Meaning |
|---|---|---|
| `fragments.dir` | `"changes"` | The folder each pull request adds its own note to. |
| `fragments.into` | `"CHANGELOG.md"` | The file a release folds the notes into. |
| `fragments.shared` | `["CHANGELOG.md"]` | Files no pull request may edit. |
| `fragments.rows` | (1 entries) | Folders of numbered rows folded into a table (each with `dir`, `into`, `prefix`). |

### `sandbox`

| Key | Default | Meaning |
|---|---|---|
| `sandbox.runtime` | `"none"` | `none`, `docker` or `podman`. A runtime turns the relay on. Set-up asks for it, and for `sandbox.image`, when real work has no container named and you press Enter where it asks where the agents run; a later set-up keeps what is named. |
| `sandbox.image` | `""` | An image with python3, git and the model tools; you build it. Set-up and doctor check that it is on this computer, and say what to build when it is not. |
| `sandbox.where` | `"container"` | `container` or `this-computer`. Only the value on `main` counts, never a file in a working copy. `this-computer` is the owner's recorded choice that real work runs its agents on this computer, as the owner, with the owner's own reach (and, when the checks run on this computer too and no wrapper is set, the tests of a change run as the owner; a separate checks machine still needs its container wrapper); a project that names a container runtime keeps using it. Made with `factory choose where this-computer` (or answered in set-up) and approved on the page like any settings change; doctor, the page and the runner's start say what it means. |
| `sandbox.user` | `"auto"` | `auto`: your uid, never 0; else a numeric `uid:gid`. |
| `sandbox.network_allow` | `[]` | Hosts the box's HTTPS proxy may reach (model calls do not use it). `*.example.com` matches subdomains only. |
| `sandbox.network_ports` | `[443]` | The ports the proxy may use. |
| `sandbox.model_access` | `"signin"` | How a model tool reaches its service from the container. `signin`: your subscription, with no API key: each agent's container holds its own tool's sign-in and no other (Claude Code's long-lived token from `claude setup-token` when `CLAUDE_CODE_OAUTH_TOKEN` is set where the runner runs, else a copy of its sign-in file without the refresh token), and the proxy lets it reach that tool's own hosts (`doctor` names them) and no other. Not asked at set-up: `doctor` says which is in use. `relay`: the relay makes the model calls with `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` set where the runner runs, so no sign-in is in the container; this is metered API use. |
| `sandbox.pids` | `512` | The most processes in a box. |
| `sandbox.tmp_mb` | `512` | The size of a box's temporary folder. |
| `sandbox.min_free_mb` | `1024` | A container is stopped when the disk holding the boxes has less free than this. |

### `agent_budget`

| Key | Default | Meaning |
|---|---|---|
| `agent_budget.memory_mb` | `2048` | Memory per agent, above zero. |
| `agent_budget.cpus` | `1.0` | CPUs per agent, above zero. |
| `agent_budget.disk_mb` | `4096` | Disk per agent, above zero. Set-up measures one work area of the project (its tracked files that are not hidden) and proposes this number when one area is larger; doctor and `status` say when it is below one area. |
| `agent_budget.reserve_memory_mb` | `1024` | Memory kept for the runner and the system. |
| `agent_budget.host_memory_mb` | `0` | Override the machine's memory; `0` asks the machine. |
| `agent_budget.host_cpus` | `0` | Override the machine's CPUs; `0` asks the machine. |
| `agent_budget.host_disk_mb` | `0` | Override the machine's free disk; `0` asks the machine. |

### `other_family`

| Key | Default | Meaning |
|---|---|---|
| `other_family.primary` | `"secondary"` | When the primary side runs out of attempts, the job runs once on this side. |
| `other_family.secondary` | `"primary"` | When the secondary side runs out of attempts, the job runs once on this side. |

## Environment variables

These variables, set in the environment of whoever starts a command, change what the kit does. None is read from a
settings file, so no change to the project can set them.

- `FACTORY_GRADE_WRAPPER`: a JSON list of text, the start of a container command (`{work}` is replaced by the folder
  graded, and `{home}` by the run's own home folder when `gate_cache_dir` is set: mount it as the container's home, so
  the build tools find their cache copies there). The machine runs graded commands inside it. Set by whoever starts
  the machine; without it grading runs as that user. Mount only the folder graded (`{work}`) in the container, never
  the project folder or its `.git`: the graded tree's `.git` is only a pointer into the project's shared git folder,
  and a command that can see that folder can change what the kit reads. `factory doctor` reads the text of this command here, so it never says `ok` for the text: it gives a `note` that the text is what it read (a wrapper written another way can pass) and that the check run before grading, which runs one small program through the wrapper to see what it mounts, has not yet been run through a real container tool, and a `PROBLEM` when the text shows a mount wider than `{work}` (the root, the home folder, a system folder, a parent of the project, the project or its `.git`, a path that climbs out of `{work}`), privileged mode, added capabilities, the host's own namespace, a host device, a container socket, the volumes of another container or the root user. A container run (`docker`, `podman`, `nerdctl`) with no user named gets a `note` to run it as your own user (for docker: `--user` with your own ids, `--cap-drop ALL`, `--security-opt no-new-privileges`), or a change can leave files owned by root in the work folder. Nothing is printed when it is not set (see COMMANDS.md).
- `FACTORY_BUILDER_LOGIN`, `FACTORY_REVIEWER_LOGIN`, `FACTORY_REVIEWER2_LOGIN` and `FACTORY_MERGER_LOGIN`: the login for
  an `accounts` role left empty in the settings. A login in the settings wins. The merge job reads `main`'s settings
  only, so `merge_mode: job` needs the logins in the settings.
- `FACTORY_ROOT`: the project folder to work on, when it is not the current one.
- `FACTORY_LEAK_TERMS`: private names, separated by commas, that the scan looks for besides the untracked terms file.
- `FACTORY_SCAN_NO_LOCAL`: set to `1`, the scan leaves out the names it takes from this computer (the git author name and the host name).
- `FACTORY_SCAN_BYTES`: a number lower than 64000000 lowers the bytes one scan for deploy signs reads. A scan that is cut says so, and a typed "no, nothing goes live here" is not kept over it; a higher number changes nothing.
- `FACTORY_RELEASE_SHA` and `FACTORY_RELEASE_ENV`: given to the project's release commands: the version and the
  environment (staging or production) they act on.
- `FACTORY_RECORDS_KEY`: when set in the runner's environment the run records' hashes are keyed, so whoever can write
  the folder without the key cannot add or change an entry that verifies. With no key the check finds damage, not a rewrite:
  whoever can write the folder can write the whole chain again. In either case a chain cut back together with its
  `head.json`, or both files removed, is not seen by `factory records verify`, and nothing else in the kit keeps the
  count. The folder holds what agents ran and said, with secrets withheld by the kit's scan; paths, hosts and addresses
  stay in it, and a secret in a shape the scan does not know is kept in clear.

The variables that hold the tokens are named by `tokens` above.

Inside `models.<side>` three more keys are read, none of them with a default:

- `models.<side>.runtime`: the adapter, `claude-code`, `codex` or `command` for any other tool. Default: taken from the
  command's name. [CODEX.md](CODEX.md) says what each runtime enforces.
- `models.<side>.prompt`: for `command`, how the prompt reaches the tool: `stdin`, `arg` (a `{prompt}` item) or `file`
  (a `{prompt_file}` item).
- `models.<side>.wrapped`: `false` says the kit cannot wrap the tool in the sandbox; `real` mode refuses it.

The runner always posts a `factory/scan` status on each pull request head (or the machine does, with `checks_on:
machine`): a scan of the added lines for secrets and for private details secret scanners miss.
