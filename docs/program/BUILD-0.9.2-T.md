# Build 0.9.2, Track T: trusting the project's own test programs, in part

This is a plan, as of 2 December 2026, for track T of the 0.9.2 build; status: design only, nothing built. It delivers
this file and the failing tests in `tests/test_t092_trust.py` (each marked `@unittest.expectedFailure` with its
known-issue id; a control with no mark passes today and must keep passing). The base is the integration branch after
merging main at the 0.9.1 release. No product code is written before the other-family review of this design passes.

The owner chose a partial step. Kilburn runs the tests a second time itself, in a fresh copy, with the project's own test
settings and plug-in files left out where the runner allows, and believes only a report it reads itself (a file at a path
the kit chooses), never text a test program printed. A fully separate checking machine, where nothing the project wrote
shares a process or an account with the check, stays a 0.10.0 item. Section "What stays open" says what the step does
not close, in the words the known-issues page will carry.

| Task | Known issue | What is wrong today | Where |
| --- | --- | --- | --- |
| T1 | KI-11 | code under test that ends the process before the runner's end line lands a change: the gate and the acceptance check decide on an exit status and text | `sfk/gateprofile.py`, `sfk/mergejob.py`, new package `rerun/` |
| T2 | KI-29 | a `judge_cmd` that is a program of the project prints a pass line and the check believes it | `sfk/mergejob.py`, `rerun/` |
| T3 | KI-20 | the show command runs in the change's own tree and can print an empty plan, which the owner is then asked to approve | `infra/run.py`, `infra/plan.py` |

## What happens today (each reproduced; the failing tests are the reproductions)

**KI-11.** A project whose `test_cmd` is `python3 -m unittest discover -s tests`, with a test that needs `src/feature.py`
to return two. A change adds `src/feature.py` that begins `import os; os._exit(0)`. The runner imports it while it
collects the test, the process ends with status zero before any result is written, and the grade merges the change. The
honest broken version (`value()` returns one) is refused with "test_cmd failed", so the check works when the code is
honest. The gate (`gates._run_tests`, `gateprofile.run_set`) decides by the exit status alone. The acceptance path
decides by `verdict()`, the runner's printed lines and the status together; that path is already guarded for the shapes
a spec or build can add (a package file, a `conftest.py`, a module named like the standard library, an import of code
under the task's paths: see `tests/test_attacks_h2_round6.py`), so the open shapes there are a printed pass line plus a
quiet exit from code that shares the test's process, and a plug-in the project's own settings load.

**KI-29.** The judge command (`judge_cmd`) is the profile's runner, but a project may name its own program, and the
program may be a script of main's tree, which a change that landed earlier wrote. Probe: main holds `tools/judge.py`
that prints a unittest pass block and exits zero, the project's `judge_cmd` runs it, the landed spec's acceptance test
fails, and the build merges. With the profile's own judge the same build is refused ("the build must make it pass").

**KI-20.** `infra/run.py:made()` checks out the change's head, then runs `infra_plan_cmd` and `infra_show_cmd` inside that
tree. The text of the command is main's (`cfg`), and a first word that is a path in the checkout is refused, but the
tree the show runs in is the change's: `python3 -c "print(open('infra/plan-says.json').read())"` prints the file the
change wrote beside the binary, and the page asks the owner to approve what that file says. Probe: a change that makes
the binary change three things and a show that reads the lying file lands an approval item with the lying words. The
hash is of the binary, so an approval stays bound to the binary; what is wrong is the words the owner reads.

**Release order (the owner's priority change).** Functionality comes first. This track is designed now and built after the
functional waves, and it never holds 0.9.2: if it is not ready, 0.9.2 ships without it and it follows next. The build is
lean (one package, three call sites) and the extra run is behind the `rerun` setting below.

## Shared design: a new package `scripts/rerun/`

One package, none of it in the core except the single call site and the refusal.

- `rerun/report.py`: `read(path, kind)` returns `{case id: 'passed' | 'failed' | 'error' | 'skipped'}` from junit XML or
  the kit's own JSON; it returns nothing for a file that is missing, empty, not well formed, has no case, or names one
  case twice (a missing file is how an early end shows). The reader never looks at a runner's printed text.
- `rerun/commands.py`: `build(profile, files, report, dir)` makes the isolated command for a runner, from fields the
  profile files carry (`profiles/*.json`, data not code): `report_kind`, `rerun_cmd`, and `rerun_env`. For pytest:
  `{python} -E -s -m pytest -q -c /dev/null -p no:cacheprovider --rootdir {dir} --confcutdir {dir} --junitxml {report}
  {files}` with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and `PYTEST_ADDOPTS` emptied. The working folder stays on the path (`-E -s`,
  never `-I`): measured on a flat-layout project (`tests/test_f.py` importing `src.feature`), `-I` fails with "No module
  named 'src'" (and still fails with `PYTHONPATH` set, because `-I` ignores it) while `-E -s` passes. The doctor gains a
  probe on a flat-layout stub and on a `src` layout stub, so a flag set that fails an honest project is found at set-up.
  Plug-ins that a runner loads by entry point (asyncio, django, xdist) are dropped by `PYTEST_DISABLE_PLUGIN_AUTOLOAD`; a
  project that needs one names it in `rerun_plugins` (a list, empty by default) or leaves the rerun in `report` mode. For unittest: the kit's own runner file
  (`rerun/unittest_report.py`) that runs the suite with its own result object and writes the JSON report at the end,
  with a final line that says the run ended (the file is written once, at the end, by an atomic rename). For gradle and
  maven the report the tool writes by itself (junit XML in the build folder) is read after the run, from a folder the
  kit empties first. For the two JavaScript runners the kit names an output file (`--json --outputFile`). For `shell`
  and for sbt there is no report the kit can ask for without editing the project: they stay at today's trust and the
  status line says "not rerun: this runner has no report" (see "What stays open").
- `rerun/decide.py`: `check(cfg, composed, files, said)` returns '' or the words of a refusal. It makes the fresh copy
  from the composed commit's objects (`git archive` into a new folder made after the project's own commands ended, the
  way `judge_run` unpacks main's tar), runs `commands.build(...)` there through `run_cmd` (so the wrapper, the timeout
  and the clean environment are the ones every graded command already has), reads the report, and refuses when:
  the file is not there, or the case set is not the expected one (every acceptance file the spec added, each with at
  least one case; for the project suite, no fewer cases than main's last recorded run minus the cases the change
  removed, named in the diff), or any case is not 'passed', or the runner's status disagrees with its own report
  (zero with a failure, or not zero with none). The words name the file and the disagreement, never the program's text.
- The printed lines of the first run stay one more input and can only add a refusal; they never make a pass.
- `profiles/*.json` gain the three fields; `factory doctor` gains one line per profile ("the rerun's command was tried
  on a stub test and its report was read").

New setting `rerun` (core default list in `common.py`, one line): `"acceptance"` reruns only the acceptance tests (opt-in), `"all"` also reruns the project's suite (the owner's choice for a
project that wants the gate's early-exit case closed), `"report"` runs the rerun and says on the page what it would have
refused, but refuses nothing, and `"off"` keeps today's behaviour and says so on the page. **The default for the whole
0.9.2 line is `"report"`** (the reviewer's decision, because no flag set is yet shown on real projects): `"acceptance"`
and `"all"` are opt-in, and the default changes only after the timing table below is filled and the doctor's probes pass. New setting `rerun_max_seconds` (default six hundred): a suite whose first run took longer is not rerun
and the status line says "not rerun: the first run took N seconds" (a loud skip, never a quiet one).

### Cost, measured here (this container, three runs each, seconds)

| What | Run time | Same with the rerun's isolating flags and a report |
| --- | --- | --- |
| a one-test project, `unittest` | 0.04 | about 0.05 (the kit's runner file) |
| a one-test project, `pytest` | 0.18 | 0.35 (0.84 on the first, cold run) |
| a one-test project, `sh` acceptance test | 0.00 | not rerun (no report) |
| the kit's own `tests/test_b092_delivered.py`, `pytest` | 11.0 to 11.6 | 11.1, passes |
| the kit's own `tests/test_attacks_judge.py`, `pytest` | 21.9 to 22.5 | 22.2, **one test fails**, `NineQuestions.test_set_up_that_fails_or_is_stopped_at_each_step_leaves_the_project_as_it_was` (a set-up test whose own helpers reach the interpreter through the environment, which `-E` drops): the false refusal the `report` default exists to find |
| the kit's own `tests/test_mergejob.py`, `pytest` | 78.8 | 75.1, passes |
| the kit's whole suite, `pytest` | not measured here: it runs longer than this session; measured at build | |

With the default (`"report"`) the extra run still happens, so a normal card still pays for it; a project that finds that too
slow sets `"off"` or `rerun_max_seconds`. With `"acceptance"` a card pays only for its acceptance tests again, usually
seconds. With `"all"` the second run costs about the first run again, and the gate and the grade both go through
`run_set`, so `"all"` doubles four runs of the suite a card meets, not two (the clone, the merge and the review do not
double). The fixed part per run is the second start of the runner (0.2 to 0.4 seconds for pytest).
The example project `examples/hello` holds only `sh` acceptance tests (no report, no rerun), so for it the cost is zero
and the step reports "not rerun: this runner has no report". The kit's own example numbers above are the closest
projects with a real suite; a project that finds the doubled time too slow has two settings: `rerun: "acceptance"` (the
acceptance tests are usually seconds) and `rerun_max_seconds`. The numbers are to be measured again with the real build,
on the kit's own suite with the flags, and put into the change note.

## T1: KI-11, the run must end at the runner's own end and be read from a file

**Design.** In `grade()` (mergejob.py), after `without_acceptance` plus `gateprofile.run_set` pass, and after each
acceptance test's `verdict()` passes, one call: `rerun.decide.check(...)`. A refusal becomes the grade's failure text
(the same channel as "test_cmd failed"), so the card fails with a sentence that names what the second run saw ("the
second run ended without writing its report: the code under test ended the process"). `gates._run_tests` for the
per-card gate gets the same call through `gateprofile.run_set` (one site), so the gate and the grade share a path.

**Data.** The report file lives in a kit-made folder inside the fresh copy's parent, named by a random token, and is
read once; nothing of it is kept except the case count, which is recorded in the run record (`runs.json`) so a later run
can be compared (main's last count).

**Files.** `scripts/sfk/mergejob.py` (the call after `verdict`, about the places where `said = verdict(...)` is used),
`scripts/sfk/gateprofile.py` (`run_set`), `scripts/sfk/common.py` (the two settings and their checks), `profiles/*.json`,
new `scripts/rerun/*`. Overlap with the other tracks: mergejob.py's acceptance path is also touched by wave 2 (large
projects walk) and track C's evidence reading; the call site is five lines and goes in last, after their merges; no
other function is edited.

**Sibling search.**

| Query | Hits judged |
| --- | --- |
| `grep -rn "verdict(" scripts` | `mergejob.py` two call sites (acceptance, per test): both get the call. `flow.py sort_verdict`, `commandline/dispatch.py`, `infra/apply.py`, `analysis/checker.py`: verdicts about comments, leaks, applies and statements, not test runs: no change. |
| `grep -rn "run_set(\|_run_tests(" scripts` | `gates.py` (five uses of `_run_tests`: the per-gate and per-area runs) and `gateprofile.run_set`: the gate suite; covered by the one call in `run_set` when `rerun` is `all`; the per-area runs inside `gates.py` are the same command per area and reuse `commands.build`. `projectasks/proofnotice.py` runs a practice proof for the owner's page: it only says how a run would end; it merges nothing: judged not needed, and said so in "What stays open". |
| `grep -rn "acceptance_passed_patterns\|acceptance_ran_patterns" scripts` | `common.py` defaults, `pack.py`, `gateprofile.py`, `mergejob.py`: the text patterns themselves; they stay the first run's input (a refusal can come from them, a pass cannot). |
| `grep -rn "hidden_check_cmd\|def hidden_failures" scripts` | `mergejob.py hidden_failures`: the hidden checks run the project's check program and read only the status. They are a different kind (the planning side's files, run after the open ones pass): left out of this step and listed as not covered. |
| `grep -rn "canary_run" scripts` | `mergejob.py`: a canary for tools that share a process with the test; it proves the runner starts, not that a pass is real: unchanged. |

**Acceptance tests (named; marked tests are in `tests/test_t092_trust.py`).**
1. `test_code_that_ends_the_process_before_the_runners_end_line_lands_nothing` (marked KI-11, fails today: the change
   merges). 2. `test_a_change_whose_test_fails_is_refused` (control, passes today). Added when built, each with a removal
   proof run: a project suite whose product prints a pass block and exits zero; a project whose settings file names a
   plug-in that rewrites results (pytest, `-c /dev/null` ignores it; the report shows the real failure); a run whose
   report is missing; a report with a failure under a zero status; a report with fewer cases than the spec added; the
   same suite with `rerun: "off"` (today's behaviour, said on the page); a suite too slow for `rerun_max_seconds` (the
   skip is said); a runner with no report (said, and the first run's result stands).

**Not covered (for the known-issues page).** Code that runs in the test's process and rewrites the result before the
runner writes the report (for example, code under test that patches the runner's result object) still passes: the second
run shares the account, the machine and the interpreter with the first. A project command that writes to the report path
from a second process after the runner finished. A runner with no report (`shell`, sbt). Anything a test does outside
its own folder. These need the separate checking machine (0.10.0).

## T2: KI-29, the judge's word is compared with the kit's own run

**Design.** After `judge_run` decides with `verdict()`, and before the grade counts the test as passing, `rerun.decide`
compares: the judge's decision (pass or fail) with the kit's own rerun result for the same test file. Outside `"report"`
mode (a project that sets `rerun` to `"acceptance"` or `"all"`), any disagreement, in either direction, refuses the card
with "the judge command said X; the kit's own run said Y; nothing lands on a disagreement". A judge
that says fail while the kit's run says pass is also refused (a project would otherwise be told to fix a test that is
fine, and a disagreement means one of the two programs is wrong). In `"report"` mode, the default, nothing is refused: the
page says what would have been refused. When the profile has no report kind (no rerun), the
judge's word stands as today and the status line says the judge was not checked.

The judge command is already run from main's files (`.judge-*/main`); the rerun runs from the composed tree, so the two
differ on purpose: the judge proves the test against main's settings, the rerun proves the test against the change's
code with no settings. A test that passes under one and fails under the other is exactly what is refused.

**Files.** `mergejob.py` (the call, in the same two places), `rerun/decide.py` (`agree(judged, reran)` ten lines),
`profiles/*.json` (fields above). No other file.

**Sibling search.**

| Query | Hits judged |
| --- | --- |
| `grep -rn "judge_cmd" scripts` | `mergejob.py judge_run`, the two places that test whether the judge applies (`acceptance_edits`, the isolation check near line 2003 and 2056), `gateprofile.py` (profile settings), `common.py` (the setting list): only `judge_run` decides; the others ask whether a judge is set, unchanged. |
| `grep -rn "judge_" scripts --include=*.py -l` | `onboarding/wizard.py` and `chatstart/*` write the setting; `factory doctor` tries the judge on a stub (`tests/test_w21_judge_doctor.py`); the doctor line gets one more probe: a forged judge fixture must be refused. |
| `grep -rn "fixtures" profiles/*.json` | each profile has pass, fail, broken and empty fixtures for the text patterns; the report reader gets the same four fixtures per kind. |

**Acceptance tests.** `test_a_judge_that_prints_a_pass_for_a_test_that_fails_lands_nothing` (marked KI-29, fails today:
the change merges) and `test_a_failing_test_is_refused_by_the_ordinary_judge` (control). To add when built: a judge that
prints a fail for a passing test; a judge and a rerun that agree on a pass (lands); a judge that agrees but whose rerun
has no report (judge stands, status says it was not checked); a judge that disagrees only on a skipped case.

**Not covered.** A judge and a code under test that together forge both: the rerun and the judge share the account and the
interpreter. A judge that is correct but a test that passes under main's settings and the change's code in both runs
by an in-process patch (see T1). The judge's own folder stays writable (as the judge's doc already says).

## T3: KI-20, the plan words come from main's show, and an empty plan on an infrastructure change is refused

**Design.** In `infra/run.py:made()`, the plan command still runs in the change's tree (it must: it plans the change),
and writes the binary. The show command no longer runs there: a second checkout of main's tip as merged (the same
`checkout(root, main_sha)`) is made, the binary is copied into it, and `infra_show_cmd` runs there (boxed, same wrapper,
`FACTORY_INFRA_PLAN` pointing at the copy). A show that is a script of the repository is then the script main has, the
one a reviewed change landed. The first-word check is kept and now also runs against main's tree. `infra/drift.py`
already runs its show at main's sha (`release.run_at(root, cfg, sha, ...)`): unchanged.

A second refusal, in `infra/plan.py`: `refuse_empty(got, touched)`: when the change touches the infrastructure paths
(`touches()`, the existing `infra_dir` prefix, plus the new optional setting `infra_paths`, a list of globs, because
one folder is a narrow reading of "infrastructure") and the plan the show printed has nothing made, changed or removed,
the card fails with "the plan is empty but this change edits infrastructure files (NAMES): an empty plan is not
shown to the owner for approval". The exception, said in the sentence, is the one an owner decides: a setting
`infra_empty_ok_paths` (globs; default none) for folders whose changes legitimately plan to nothing (comments, docs).

**Data.** `infra_paths` and `infra_empty_ok_paths` in `common.py`'s list (two lines and their checks). The record
`.factory/infra/<hash>/` keeps what it keeps today.

**Files.** `scripts/infra/run.py` (about twenty lines), `scripts/infra/plan.py` (about twenty), `scripts/infra/words.py`
(two sentences), `scripts/sfk/common.py` (settings and checks). Overlap: `plan.py` of the core (`sfk/plan.py`) is
unrelated; `infra/plan.py` is the package module. `mergejob.py`'s `risk_labels` reads the same `infra_dir` prefix: it is
extended through one shared function `infra.run.touches(paths, cfg)` so the label and the refusal agree.

**Sibling search.**

| Query | Hits judged |
| --- | --- |
| `grep -rn "infra_show_cmd" scripts` | `common.py` (default, needs-show warning, path check): unchanged. `infra/drift.py`: runs at main's sha: already right. `infra/run.py` two places (first-word check, the run in `made()`): the run moves to main's checkout. `infra/words.py`: wording. |
| `grep -rn "infra_dir" scripts` | `infra/run.py touches()`, `sfk/mergejob.py risk_labels`: both read one folder; both go through the one function. |
| `grep -rn "checkout(root" scripts/infra` | `made()`, `apply.py` (the apply runs at the approved sha, with the project's apply command: not a plan reading, unchanged). |
| `grep -rn "cost_cmd" scripts/infra` | the cost command runs in the change's tree beside the plan; the number is not what the owner approves by words but it is spend: left in the change's tree, and listed as not covered. |

**Acceptance tests.** `test_a_show_that_reads_the_binary_tells_what_the_binary_does` (control) and
`test_an_empty_plan_for_a_change_that_touches_infrastructure_is_refused` (marked KI-20; fails today: an approval item
with the lying words is made). To add: a show that is a script of the repository and was changed by this very change
(the main copy runs, the words are the binary's); an empty plan for a change that edits only an empty-ok folder (still
asks); a plan that is truly empty for a comment-only change inside `infra_dir` (refused with the exception named in the
sentence); a change that edits no infrastructure path and prints an empty plan (not refused: nothing to refuse).

**Not covered.** A show that is a program on the checks machine which itself reads a script of the repository (the tool
on the path that runs repository code, as the issue says): the kit has no way to see that without the separate checking
machine. A change that edits the plan command's inputs in a way the binary reflects falsely (the plan command is the
change's tree on purpose). The cost command (above).

## What stays open: the draft wording for the known-issues page

These replace the rows' text; the target is "0.10.0" for what is left.

- **KI-11 (High, narrowed).** Kilburn now runs the tests a second time in a fresh copy of the change, with the project's
  own test settings and plug-in files left out where the runner allows it, and believes only a report file it reads
  itself; the report file lives where the code under test can write it. Code under test that only ends the process or prints the runner's result line no longer passes (in a project that sets the rerun to `acceptance` or `all`; the default only reports what it would have refused). What is left: code
  that runs in the test's own process and rewrites the result before the runner writes its report, a plug-in the runner
  loads without being asked on a runner that has no way to switch that off, and a runner that offers no report
  (`shell`, sbt). The second run uses the same machine and account as the first. A separate checking machine is 0.10.0.
  *Stands against it:* the other side's review of every build, the hidden checks, your approval.
- **KI-29 (High, narrowed).** The judge command's report is compared with Kilburn's own run of the test; in a project
  that sets `rerun` to `acceptance` or `all`, a pass the judge writes for a test the kit's run fails, or the other way
  round, is refused. The default only reports what it would have refused, so by default the row is as it was. What is left: a judge and code under
  test that forge both runs together, and a runner with no report, where the judge's word stands and the page says it was
  not checked. *Stands against it:* keep the judge command in a file only a change you approve can edit; review.
- **KI-20 (Medium, narrowed).** The show command runs from main as merged, not from the change under test, and a change
  that edits infrastructure files and shows an empty plan is refused. What is left: a show command that is a program on
  the checks machine which itself runs a script of the repository is not seen, the cost command still runs in the
  change's tree, and an empty plan is refused only for the folders the settings name (`infra_dir`, `infra_paths`). *Stands against it:* use a show command that is a program on the checks machine, your approval.

**Build notes from the approval.** The doctor's src-layout stub is exactly the form that breaks `-c /dev/null`: a
`pytest.ini` with `pythonpath = src` and no `conftest.py`. `commands.build` carries the safe ini keys read from main's
file (`-o pythonpath=...`, `testpaths`) instead of dropping them, and this is fixed before `"acceptance"` or `"all"` can
ever be a default. The first build upload carries two controls: an honest flat-layout project passes the flags, and the
ini-`pythonpath` src project passes once the carry is built.

**The honest flat-layout control** (an honest flat-layout project passes the rerun's command, and the same project fails with `-I`) is written with the first build upload, not before it. The failing kit test named in the timing table is the example the `report` mode shows on the page.

**Notes from the review, taken in.** In-process forging still passes (code that, at exit, rewrites the junit file and ends
the process with status zero): stated as open; the later step is a report written by a separate wrapper process. The
empty-plan half of KI-20 is not called closed until `refuse_empty` has its own tests (listed above, written first when
it is built). A first rerun with no recorded run for the project is accepted and its case count recorded; case counts that
vary by design (parametrised, data-driven tests) are compared as "no fewer than the recorded count minus the cases the
change's diff removes", and a project may set `rerun_min_cases` to turn the comparison off. A judge-fail with a kit-pass
refuses only when the rerun is not in `report` mode.

## As built: the gate piece

The `rerun` setting is wired into the merge job: `rerun_check` after each acceptance test the judge passes, `rerun_suite`
after the project's own suite for `all`, and `rerun_problem` (core) decides from the facts `rerun.decide.facts` returns.
The claim, in the words SETTINGS.md and the known-issues rows use: the second run catches an early exit, a printed pass
line and a plug-in the project's settings load; it does not stop a test in the copy that rewrites its own result. The
copy takes main's `conftest.py`, `sitecustomize.py` and `usercustomize.py` only (none where main has none), and a change
that adds, edits or removes one is refused in `acceptance` and `all` and only said in `report`. `PYTEST_PLUGINS` is empty,
`rerun_plugins` names the plug-ins to load, a `pythonpath` in `pyproject.toml` is carried (read by hand: the older
interpreters have no TOML reader), the doctor probes a flat, a `pytest.ini` and a `pyproject.toml` layout from an empty
folder, and a real-pytest test pins that a `conftest.py` forging a pass does not reach the copy and that `--confcutdir`
is what keeps a parent folder's hook out. A suite with no test left once the acceptance tests are taken out (exit
status five) is not refused. In `report` mode the lines go to the grade's log; showing them on the page is not built.

## Core and package budget

Measured by counting `scripts/sfk/*.py` and `scripts/factory.py` on the integration branch: twenty-five thousand two
hundred and eighty-eight lines against a ceiling of thirty thousand. Estimates, from reading the code; each is measured
with `factory ceilings` when built and a task that needs more says so before it lands:

| Task | Core, net | Package | How the core stays small |
| --- | --- | --- | --- |
| T1 | 30 | 380 in new `scripts/rerun/` (report 90, commands 110, decide 120, unittest runner 60) | one call after each verdict and in `run_set`; two settings with checks in `common.py`; the profile fields are data |
| T2 | 10 | 20 in `rerun/decide.py` | the same call site |
| T3 | 4 | 90 in `scripts/infra/` | `touches` shared, the show and the refusal in the package; settings listed in `common.py` |
| Test files | 0 | about 600 in `tests/` | |

The new package name `rerun` is added to the table in `tests/test_what_the_core_calls.py` (class: `reads`, it reads
the report file and answers yes or no).

## File overlap with the other builders

- `scripts/sfk/mergejob.py`, the acceptance path: tracks A, B, C and wave 2 (large projects, set-up) also edit it. This
  track adds the call at three sites and changes no function body. It lands after those merges, rebased.
- `scripts/sfk/gateprofile.py` (`run_set`): the same, one call.
- `scripts/sfk/common.py`: setting lists (four lines): a trivial conflict at worst.
- `scripts/infra/run.py`, `scripts/infra/plan.py`: track C's evidence and reporting read the plan record and not these
  functions; no other track edits them, to the best of the lists the coordinator gave.
- `profiles/*.json`: the profile files carry three new fields each; no other track edits them.
- `runner.py`, `flow.py`, `queue.py`, `evidence.py`, `plan.py` (core): not touched.

## Risks (the three biggest)

1. **The rerun's isolating flags change what the project's tests do.** A suite that needs its `pytest.ini`, a plug-in or
   a fixture the settings load fails the rerun with no fault in the change, and every card then fails. Held down by
   `rerun: "acceptance"` and `rerun: "off"`, a doctor probe on a stub, and a first run in practice mode that says what the
   rerun would have refused without refusing.
2. **A false sense of closure.** The step stops the printing and the early exit, not an in-process patch of the result.
   The wording above says so, and the known-issues rows stay High. The risk is in how the owner reads "narrowed".
3. **Time.** The second run doubles the test step. The measured cost and the two settings are in this file; the skip
   for slow suites is loud on the page, so no card passes on a skipped second run without saying so.

## What only a real GitHub and a real project can show

How the rerun's flags behave on the owner's own suites (fixtures, plug-ins, settings; entry-point plug-ins are dropped), whether a terraform or tofu plan that uses a provider directory in the project still plans in a fresh copy, how long the second run takes on
a project with a long suite, and whether Gradle and Maven report folders are where the kit expects on the owner's
setups. The tests here use the stand-ins and a unittest project.

## Open questions for the reviewer

1. The default is `"report"` (approved), and in `"report"` mode only the acceptance tests are rerun (seconds); the whole
   suite is rerun only with `"all"`. The default's cost, in one sentence for the page: a normal card pays the acceptance
   tests' time again and refuses nothing. The gate's early-exit case (the marked KI-11 test) is closed only for a project
   that sets `"all"`.
2. Should an empty plan for a change that edits only `infra_empty_ok_paths` still ask the owner, or pass? The design
   asks (a quiet pass is what KI-20 is about).
3. The report path is a file the account can write: is a random folder name enough for this step, given that the
   same-process forging stays open and is named as open?
4. A disagreement where the judge says fail and the kit's run says pass is refused here. Is that right, or should it
   fall back to the kit's run and say so?
