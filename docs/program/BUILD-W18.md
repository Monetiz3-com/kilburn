# Wave 18: what go-ahead round 1 found

This is a plan, as of 26 November 2026, for wave 18 of Kilburn's own build; status: built in the third landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Round 1 ran on the second landing (commit `ed661e7`, on main). Sixteen fresh agents, none of whom had seen an
earlier report, with the network blocked and a home folder of their own: three through a new, complex project, three
through a half-built project being adopted, two through the whole tree. They tried 350 cases. 240 worked. They
reported 98 findings; a second agent tried to refute each, and 56 stood: 9 blockers, 41 gaps, 6 small ones. They
are all here, in the words of the agent that confirmed them.

The round was not clean, so it does not count towards the go-ahead. The next round runs on the landing that carries
these fixes.

**How a builder closes a line.** Run it on the head first. If it no longer happens, say which commit and which test
holds it. If it does, write the attack as a test through the real path, see it fail, fix it, and state the line
whose removal fails the test. One push per line. Before every push: `python3 tests/fast.py` (it now also runs the
change-note check and the lint). The code has a ceiling of 21,500 lines on main: add no line you can avoid, and
never cut the words that explain the code to make room.

**Rulings that go with the lines.**

- The first hour, as the guide tells it, must work for an owner in practice mode who presses Enter where the guide
  says to (1, 2, 3, 50): where an answer has no safe default, set-up asks again in plain words; it never writes a
  blank account to main; and every item the page shows in practice mode carries the one line the owner copies.
- A halt is on or off, and one reader says which (9): a halt file that is empty or cannot be read means stopped,
  for the page and for the machine pass alike; the pass never crashes on it.
- The machine's own urgent card is a card like any other for the path that lets a main-fixing change be graded
  while main is failing (5): its spec too.
- A secret is looked for before anything is pushed and in everything that reaches main's history (10, 12): the
  plan's text, a pull request's title and its commit messages.
- A wait is read from the tool's own exit and error lines, never from the words of the model's answer (15).
- A setting that names a thing which must exist (a hook rule, a wait, a container tool) is checked against the
  things that exist, in the one settings check (39, 40, 54); a setting the code reads is in the defaults (41, 42).
- What the kit opens after the cut-over, the kit can land (31): its own settings changes go through the factory's
  own lander like its plan does.


## Builder 7 (flow, runner, merge job, guard)

- **5 (blocker).** The machine's urgent card for a red main can never land its spec while main is red. Reproduced.
  repairs_main() and the red-main branch of machine_once() deliberately pass the urgent card's spec and build
  through pass_once, and its docstring names the spec. But grade() (mergejob.py:1042-1046) runs the whole test_cmd
  on main plus the PR for every kind, including spec. The urgent spec PR #4 got factory/grader failure 'test_cmd
  failed' because main's own ordinary test is red. The urgent card has one attempt, so it parks. The exception is
  dead for the spec step whenever the red test is not under acceptance_tests, which without_acceptance strips. An
  owner can fix main outside the factory, but the machine's own mechanism cannot work.
- **9 (blocker).** An empty merge-halt file is 'Landing stopped' on the page but the machine pass lands changes; an
  unreadable one crashes the pass. Reran halt_empty.py and halt_unreadable.py on a fresh copy; both exit 1.
  mergejob.halted (mergejob.py:1753) returns read_text().strip(), so an empty file or a bare newline counts as not
  halted. decisions.py:107 treats the same path as halted by existence, and hook.halted fails closed. A person
  touching .factory/merge-halt is the natural manual stop, and the pass then merges while the page says landing is
  stopped. A directory at the path crashes machine_once with IsADirectoryError. The kit's own text says nothing more
  merges once the halt file is present.
- **12 (gap).** A secret in the pull request title lands in main's history and the scan says clean. Reproduced, and
  the real path is open. The builder prompt tells the agent to run gh pr create --title. My hook check shows the
  hook allows that command with a ghp_ token in the title. mergejob.py:1693 builds the squash commit subject from
  pr['title'], and the scan reads only the added lines (SETTINGS.md). The scan posts 'no leaks in the change' while
  the token becomes the main commit subject. The agent must already hold a secret, and the kit gives agents none, so
  I rate it a gap rather than a blocker.
- **13 (gap).** The hook halts the whole team on a routine merge conflict. Reproduced through the real hook.main
  entry. The merge job refusal 'conflict with main: rebase onto main' (mergejob.py:536) is posted as a status that
  is fed back to the builder. The build skill says nothing else about conflicts. A plain push after a rebase is
  rejected, so the natural next step is git push --force-with-lease. hook.py:375 treats that as a security rule and
  halts the team, and an unrelated card's ls src is then stopped until factory resume. Agents are barred from force-
  pushing by design, but the advice contradicts the rule and the penalty lands on every agent. An owner can resume,
  so it is a gap.
- **14 (gap).** A security-labelled card whose manifest omits risk lands its spec on one look, then is parked with
  no choice on the page. Reproduced: the spec merged with only the bot-review account, then the card was held with
  no button. SETTINGS.md:20 says risk labels apply 'for the spec and the code, the same to the runner and the merge
  job'. The merge job reads only the spec's own manifest (spec_risk), so a model that omits risk gets one look on
  the spec. risk_problem() in flow.py:868 catches the mismatch only after the spec has landed. A spec writer
  omitting risk is a plausible model error. The code stage is still held, which limits the harm.
- **15 (gap).** A model's answer that merely mentions 'authentication required' or 'usage limit' is read as a wait,
  holds a whole model side and tells the owner the AI is signed out. Reproduced. common.py wait_patterns are
  described as for 'a failure that is not the task's fault', matched against the agent's own output. The 'not signed
  in' pattern includes authentication (failed|required) and 'usage limit' includes limit reached. A builder on a
  login or rate-limiter task printing those words stores side_wait, counts no attempt, and the page tells the owner
  the AI is signed out. Only the network waits have a guard (network_wait_max); this one is bounded only by the
  720-minute wait deadline. Auth and rate-limit tasks are ordinary.
- **16 (gap).** The 'acceptance tests may not read the code they judge' check covers only Python and TS/JS, so a
  shell test that greps the source lands and a comment passes it. Reproduced. PRD item 10 and README:63 state the
  rule with no language limit. judges_its_own_build (mergejob.py:779-789) returns '' for anything but .py and TS/JS,
  with only a code comment saying a gate profile is not built yet. The manifest's accept field is itself a shell
  command, the default format in the kit's own walk, so a test of the form test -f src/export.py && grep -q 'def
  export_rows' src/export.py lands. A builder writing '# def export_rows (todo)' then passes the gate. The documents
  do not say the rule is language-limited.
- **17 (gap).** If the spec writer leaves wave_task out of the manifest, the changed-requirement guard never fires.
  Reproduced. The prompt asks the model for wave_task (agents.py:47), but tasks.py makes it optional and nothing
  refuses its absence. plan.py:313 finds landed wave tasks from the manifest's wave_task only. With it missing, the
  landed manifest has wave_task None and a later PRD change to the requirement it served passes 'plan check: ok'.
  That guard is meant to say add a task, the landed task is not reopened. The page's Done count still shows the
  requirement as served, so the two sources disagree. This is a prompt-only ask with no enforcement.
- **35 (gap).** Model-family rule is judged on the fixed ROLES table, not on the sides the `jobs` setting actually
  assigns. Reran family_by_role_not_job.py; it exits 1. flow.family (flow.py:492) reads ROLES[role][0], while
  common.side_of honours cfg['jobs'] (the documented 'which side runs each job' table). With jobs.reviewer and
  jobs.checker moved to the builder's side, config_problems is silent and a risky card is built, checked and
  reviewed by one family despite require_two_families. The default config is fine. The failure needs the owner to
  move jobs sides, so I rate it a gap rather than a blocker.
- **36 (gap).** One gate time limit read three ways: a hidden check is killed at test_timeout_minutes while the same
  command passes as `accept` under the extended limit. Reran timeout_two_limits.py; it exits 1. A 2 s accept command
  merges while the same 2 s hidden check fails. mergejob.py:866 uses the raw test_timeout_minutes, but
  gate_measured_seconds is documented as setting the limit to twice the measured time (common.py comment and
  SETTINGS.md), and gateprofile.timeout_minutes applies it elsewhere. A real adopted project with a measured gate
  and hidden checks hits this.
- **39 (gap).** hook_rules names are not checked against real hook rule names; a misspelt rule silently does
  nothing. Reran hook_rules_typo.py through the real pretool script; it exits 1. 'push-main': halt halts, while
  'push_main' passes the settings check and does nothing. common.py:664 checks only the values, and hook._rules
  drops unknown names. A hardening setting that silently fails is a real hazard. jobs names are already validated in
  the same file.
- **40 (gap).** side_waits and network_waits may name waits that do not exist in wait_patterns; the setting then
  never applies. Reran wait_names_typo.py; it exits 1. The check message says side_waits must list names of
  wait_patterns, but it only checks that they are strings. The runner compares `waited in cfg[...]`, so an unknown
  name never matches and the hold or counter never applies, with no warning.
- **44 (gap).** The agent environment allowlist drops CODEX_HOME and the proxy variables. install.py:120 installs
  skills under $CODEX_HOME/skills when the variable is set (documented in INSTALL.md:19). common.clean_env keeps
  only BASE_ENV, LC_* and the names in agent_env, so the agent runs without CODEX_HOME. It then looks in ~/.codex
  for skills and sign-in, which is not where install put them. Proxy variables are covered by the documented
  agent_env remedy. The CODEX_HOME mismatch is not documented anywhere.
- **48 (gap).** The guard's credential list omits the model tools' own sign-in files. README says the guard stops 'a
  plain read of a sign-in'. hook.py SECRET_PATH has no auth.json entry, and its lookbehind does not match
  '.credentials.json' after a dot. `cat ~/.codex/auth.json`, `cat ~/.claude/.credentials.json` and a Read of
  auth.json are all allowed, while `cat ~/.config/gh/hosts.yml` is blocked. The files that hold the agents' own
  sign-in are the obvious ones to cover.

## Builder 2 (page, release, machine, cut-over)

- **6 (blocker).** A machine killed in the middle of a production release leaves production moved and the page
  silent. Reproduced from my own copy. promote() pushes prod before any status is written, so a kill in that window
  leaves prod moved with no factory/production status. On the next pass the same record is refused as 'would move
  prod backwards or not at all', which only goes to out() and not to the page. The page shows no wait and no
  release. MACHINE.md says a hard limit switches the machine off 'whatever it is doing', and machine.py promises a
  restart 'from what GitHub shows'. That promise does not hold for release.
- **18 (gap).** The reason for a failed staging (a missing secret, say) is not on the page, so the owner's 'Try
  again' fails the same way. Reproduced. The status text names the secret, but paused() and staging_item() build
  their wording without the reason. The page issue, index.html and page.json never name it. A missing secret is a
  normal real failure. Production failures do show their reason, and FIRST_HOUR says the page says what is stopped
  and why.
- **19 (gap).** The choice for a release that was not rolled back always says 'It may have changed data', even when
  the cause was the rollback time window. Reproduced. In release_items the wording depends only on can_go_back,
  which is true whenever an old version and a rollback_cmd exist. A deploy longer than rollback_minutes, a failed
  rollback command and a data change all get the data-change sentence. A slow deploy is a normal, documented case
  (README drill 21). The owner decides drop or hold on a wrong stated reason.
- **20 (gap).** Release, halt and main items on a page with no buttons give the owner nothing to type, while the
  page says each item says how. Reproduced. press_sentence() is used only for card, plan and adopt items. Release
  items (promote, staging retry, release choice) carry no press sentence. Halt items use decisions.plainly(), which
  names approve-local with no item, version or value. FIRST_HOUR step 8 says that on a practice project 'the page
  prints, beside each item that waits for you, the one command to run', and the html says 'Each item says how to
  decide it.' Release versions appear only in page.json, so a practice-mode owner cannot promote from what the page
  prints.
- **21 (gap).** With merge_mode job and the default checks_on, a dead machine is not a first item on the page.
  Reproduced. stale_note() checks only the runner unless checks_on is 'machine'. Elsewhere (gates.py:55,
  gateprofile.py:103, common.py:614) job mode already means the machine does the checking, landing and releasing.
  The heartbeat docstring says a pass that should be running and has gone quiet for two intervals is the first item,
  and that 'a machine that died while the queue was empty is the one nobody notices'. In job mode with a live
  runner, three days of silence give an empty note and only a footer line.
- **29 (gap).** Cut-over step 2 passes while an old-queue run is still going on an earlier main sha. Reproduced
  (exit 1). cutover.finished asks gh.workflow_runs(sha), which filters actions/runs by head_sha, for main's current
  sha and open heads only. A run on an earlier main sha, a just-merged head, or a merge-queue ref is never seen, and
  step 2 records true. The step's stated purpose is that the old queue's last run has finished. The fake mirrors the
  real API filter; a real run should still confirm.
- **30 (gap).** The way back is a dead end once landing was handed over but the checklist was not complete.
  Reproduced in my own copy (exit 1). back() in cutover.py writes the settings change only when before ==
  len(STEPS). With 7 of 8 steps done and lander already factory on main, --back resets done to [], so every later
  --back sees before = 0 and writes nothing. undone_note() still prints 'undo the cut-over again: it opens the
  settings change to merge'. The state is reached through the normal flow: the owner merges the step-7 change, then
  step 8 (protect) is still open. WAY_BACK (run set-up again) is an escape, but the page line is a loop that never
  ends.
- **31 (gap).** After the cut-over, the settings changes the kit itself opens (the --back change, the retire-old-
  settings change) can be merged by nobody. Reproduced (exit 1). Step 8 makes main protected the factory way
  (enforce_admins, merging restricted to the merge account, required factory/* statuses). Settings branches are
  named factory/setup-N, which the factory-branch regex does not match for N>=2, so the machine reports 'not created
  by the factory' and posts no statuses. The owner is refused, and the merge account is refused for the missing
  required statuses. The page and WAY_BACK ('merge what it proposes', with the old checks put back last) still tell
  the owner to merge it. README item 28 lists this exact case as an unchecked question ('a change nobody can land'),
  so the kit does not handle it. I downgraded it from blocker to gap because an administrator can still edit the
  protection by hand on GitHub, which breaks the stated order but is not impossible.
- **32 (gap).** old_queue_handover has no effect on an adopted project: the hand-over code is unreachable while
  adoption is observe. Reproduced (exit 1). The wizard asks the hand-over question only in ask_existing, and the
  same wizard sets adoption: observe for every existing project. In mergejob the observe branch returns
  observed(...) before the hand-over branch, so the label is never added. The prompt promises that approved work
  will be handed to the old queue, but the answer does nothing and the page says only 'lands after the cut-over'.
  tests/test_cutover.py covers hand-over only with the default enforce adoption.
- **33 (gap).** While the cut-over is under way, an unreadable branch protection makes every machine pass and the
  page computation raise. Reproduced (exit 1). regressions() calls lapsed(), which calls old_checks_off(), which
  calls gh.protection() with no FactoryError handling. main_protected, which runs at step 8, does handle it.
  page.compute and machine_once raise, so the page is not refreshed and nothing is graded or landed. The CLI prints
  only 'refused: ... HTTP 403'. A 403 or a transient network error on the protection read is an ordinary condition
  during a cut-over, and the step that checks the same protection already handles it.
- **34 (gap).** A settings change that went stale through a hand edit is never replaced: the cut-over says 'already
  open' and the page says to merge it. Reproduced (exit 1). open_settings_pr reuses the open pull request and
  rewrites the file on its branch. Its docstring says a later run brings the pull request up to date, but a branch
  whose base predates a hand edit of the same file on main still conflicts. The page keeps 'the owner: merge the
  settings change #9' and cutover keeps printing 'already open; updated 1 file(s)'. Hand-editing the settings file
  while the kit's change is open is a plausible owner action, and nothing says to close the change and run cutover
  again.
- **51 (nit).** Production-release note shows a raw 40-character commit hash and lists an already-released card.
  Reproduced through a real failed release with no rollback. page_notes() prints the status description, whose ';
  was <sha>' suffix is a raw hash. named() is called without the old version, so already-released card 1 is listed.
  The release module says versions are named in the owner's words, 'never its commit hash'. The effect is cosmetic.
- **53 (nit).** factory summary blames a missing page issue (exit 0) when main's settings are unreadable JSON.
  Reproduced (exit 1). summary.mark_comment swallows every FactoryError, including unreadable settings on main, and
  returns None. run() then prints 'no page issue is set, so no summary is sent' and exits 0, although the page issue
  is set. Other commands (protect, cutover) report 'the settings on main cannot be read'. The message is wrong and
  the exit code hides the fault.

## Builder 3 (the first hour and set-up)

- **1 (blocker).** Practice owner who follows FIRST_HOUR: the machine pass refuses to grade, and the page blames the
  plan. Reproduced in my own copy. FIRST_HOUR step 7 says a container wrapper is for 'anything but a practice
  repository'. mergejob.machine_once (mergejob.py:1924-1925) stops with 'no container wrapper
  (FACTORY_GRADE_WRAPPER)' whenever the env var is empty, in every mode. set-up always forces merge_mode job
  (wizard.py:646). Neither doctor nor the page names the wrapper. The practice owner cannot get a plan graded. In
  the page, the plan-failure text is built from the grader's own failing line (page.py:222), so a grade that never
  ran does not give the owner a cause. I did not separately confirm the exact 'grade failed' wording for this case,
  but the refusal itself is real and contradicts the docs.
- **2 (blocker).** The page issue prints no approve command for the plan, and the words it does show are refused.
  Reproduced. FIRST_HOUR step 8 says the page prints the one command beside each waiting item. The issue body only
  has '## Plan #501, waiting for your approval (version 12-char)'. page.py:~590 prints approve-local only for rows
  whose press text contains it, and the plan row's press sentence is not shown. The card number 501 gives 'refused:
  the page waits for nothing under plan/501'. Only plan/2, the PR number, works. An owner following the guide has no
  way to form the command from the page.
- **3 (blocker).** Pressing Enter on the logins question leaves main with blank agent accounts, and the approved
  plan never lands. Reproduced. FIRST_HOUR line 243 says to press Enter at every question except the four. The
  logins_in default is 'machine' when the existing config is not yet job mode (wizard.py:~397), then wizard.py:646
  forces merge_mode job. main therefore holds builder='' and reviewer='', and with 'config' the same plan lands (PR
  closed). With Enter the plan PR stays open, review status reads 'need=one needs plan: one reviewer', and the page
  keeps asking. This is a real first-run path.
- **50 (gap).** FIRST_HOUR Part 2 says to press Enter at every question except four, but the landing-account
  question has no default and refuses Enter. With gh signed in and the four answers given, Enter at the 'account or
  app that lands work' question is refused three times, and set-up ends 'no usable answer for merger'.
  wizard.py:536-546 defaults it only to prior config or the merge-login env variable, which FIRST_HOUR never sets.
  FIRST_HOUR:123 says your own login lands the work in this run.
- **7 (blocker).** Interrupted set-up, then a clean second run, leaves settings files in the working copy and git
  pull is refused. Ran it: run 1 fails in publish (PROBLEM network lost) and leaves .factory/, docs/plan/,
  docs/program/ untracked. Run 2 succeeds and prints 'nothing here is in the way of that pull', but Journal.undo
  only restores each file to the text it had when run 2 started, which is already the written text, so nothing is
  removed. After the PR is merged, git pull --ff-only is refused (untracked files would be overwritten). Reached via
  the real setup path; a network failure and re-run is ordinary. The kit's own README item 26 lists surviving a
  network failure as an open real-run check. The stated assurance is false. The owner can recover by deleting the
  files (git names them), so it is a broken promise at the first-day step rather than unrecoverable.
- **43 (gap).** Re-running set-up with the same answers file is refused after a failed publish, and the first run
  left its files behind. The repro goes through the real `factory setup --answers` command with gh unreachable,
  which is a plausible real state. Run 1 fails at the GitHub step and leaves .factory/, docs/, src/, tests/ and a
  modified README. Run 2 with the same answers is refused at logins_in because of the leftover config. README:76
  says set-up 'leaves your working copy as it was'. The QUICKSTART:36 'leaves no file behind' sentence is about a
  refused proof, so the README sentence is the one this breaks.

## Builder 8 (plan, install, documents)

- **4 (blocker).** A second plan or a changed requirement cannot be opened once the runner has run. Reproduced.
  After one runner tick, .factory/records/ and .factory/slots/ are untracked. They are written by records.py and
  budget.py but are missing from setup.IGNORE. plan.open_change (plan.py:717-722) counts them as stray changed files
  and refuses, telling the owner to put them back. Adding the full IGNORE list to .gitignore does not help. Any plan
  change after the loops have run is blocked.
- **10 (gap).** A plan with a secret is pushed to GitHub before any scan, and the page never says a secret was
  found. Only the page-message half is confirmed. Pushing first and then gating the PR with factory/scan is the
  documented design (HOW_IT_WORKS, SETTINGS). But the page reads the plan failure text only from the grader's status
  (flow.grade_fail_line), so a scan failure with a passing grader shows 'the grade failed ... Change the plan files
  as that line says' with no line. That wording is wrong and does not help the owner.
- **11 (gap).** A new project gets no .gitignore, so install's skills and the runner's files are staged by git add
  -A. Reproduced from a README-only repository, the one FIRST_HOUR prescribes. .gitignore is written only by
  setup.init (the 'init' command, factory.py:253), which the set-up and install flow never calls. FIRST_HOUR states
  'the user-wide skills folder/ is in a new project's .gitignore', which is false. `git add -A` stages 18 skill
  files. plan open filters skills out, so the harm is limited, but it adds to the runner-state refusal.
- **46 (gap).** .gitignore is never written on the documented path, so the claim that the user-wide skills folder/
  is ignored in a new project is false. FIRST_HOUR:164 says 'the user-wide skills folder/ is in a new project's
  .gitignore'. The only writer is setup.py:113 (init --apply), and no step in FIRST_HOUR or the wizard runs it.
  After set-up and install there is no .gitignore, and git shows 18 untracked skill files.
- **45 (gap).** Set-up's spec_review question has no effect, because set-up always writes merge_mode job.
  wizard.py:404-409 asks always/risk/never, and wizard.py:646 always writes merge_mode 'job'. SETTINGS.md:19 says
  spec_review always applies in job mode, so the answer 'never' is ignored. The question text and the PRD set-up
  item both offer a choice that does nothing.
- **47 (gap).** The hidden-checks step of the planning skill is a dead end after set-up. skills/flow/plan-
  tasks.md:29 tells the agent to run `factory hidden sync`. On the runner path set-up writes no hidden setting, so
  the command is refused with 'hidden_source_dir is not set'. hidden_source_dir appears in no README, SETTINGS,
  FIRST_HOUR or MACHINE text. The agent and owner have no documented way to enable it.
- **49 (gap).** A hand-garbled settings file is refused with the parser's text and no next step, and set-up refuses
  it too. Doctor and setup both print only 'refused: ... is not valid JSON: <parser text>'. Setup reads and parses
  the existing file before asking anything, so the usual remedy ('run set-up again', used for other bad settings)
  refuses the same way. The message has no next step, and set-up cannot repair or replace the file.
- **52 (nit).** Install says the project 'has no factory settings yet' after set-up has been merged. install.py:307
  picks the 'no factory settings yet' wording whenever guessed_existing is true, even with .factory/config.json
  present on main and in the folder. The reason printed is false for that state. Reproduction runs and exits 1.
  Wording only; the rules are correctly left alone.
- **55 (nit).** DESIGN.md names a SQLite store file and sfk/store.py that do not exist. DESIGN.md:158-160 says 'What
  stays is the store file .factory/factory.db ... the store's own grants (sfk/store.py), and a test holds it to this
  file'. scripts/sfk/store.py does not exist and nothing imports sqlite3. The sentence is stale text, but it is
  false as written.
- **56 (nit).** The wave report cannot produce two measures its skill demands: owner minutes, and predicted against
  actual size. skills/flow/learn.md step 1 asks for owner minutes and predicted against actual size, 'from the
  records'. report_wave rows carry neither, and no record holds owner time. The skill therefore asks for data the
  kit does not keep. The impact is small because an agent writes the report.

## Builder 5 (settings)

- **37 (gap).** Records mode accepts an owner name that is an agent login; every approval path then refuses it,
  contrary to SETTINGS.md. Reran owner_is_agent_records.py; it exits 1. SETTINGS.md line 36 says an agent's account
  is never the owner 'by records as by reviews', and approvals.who_problem enforces that in both modes.
  rule_problems (common.py:709) skips the check in records mode, so doctor is silent and approve-local refuses at
  first use.
- **38 (gap).** Two definitions of 'a wave file': hidden-check proof treats any *.json under wave_dir as a wave and
  writes false page notes. Reran wave_two_definitions.py; it exits 1. hidden._waves (hidden.py:125-129) takes every
  .json under wave_dir except 'as-is', while queue.is_wave_file accepts only wave-<n>.json or w<n>.json. A data file
  such as docs/plan/budget.json on main becomes a phantom wave with a planted proof and a misleading page note. The
  docs/plan folder can hold such files.
- **41 (gap).** A documented, code-read setting `secret_scanner` is missing from DEFAULTS, so setting it makes every
  command refuse. Reran secret_scanner_not_a_setting.py; it exits 1. SETTINGS.md:43 documents secret_scanner and
  leaks.py:113 reads it, but it is not in DEFAULTS, so factory status refuses with 'not a setting the kit knows'.
  The documented option cannot be set, though the default 'auto' still works.
- **42 (gap).** secret_scanner is documented in SETTINGS.md and read by the code, but doctor and every command
  refuse it as an unknown setting. I reproduced this through the real CLI. A project whose .factory/config.json
  holds {"secret_scanner":"builtin"} gets 'secret_scanner is not a setting the kit knows' from both `factory doctor`
  and `factory status`, and the factory refuses to start. The key is documented at docs/SETTINGS.md:43 and read by
  leaks.py:113. It is missing from common.DEFAULTS.
- **54 (nit).** sandbox.runtime is judged three ways: settings check passes any text, relay.sandboxed counts any
  non-'none' text as a sandbox, run refuses it. Reran sandbox_runtime_three_readings.py; it exits 1. The settings
  check passes 'Docker' and relay.sandboxed counts it as a sandbox, but SETTINGS.md allows only none, docker or
  podman. The fault is real, but `factory run --once` refuses it with a clear message before any agent starts, so
  the harm is a late error, not a wrong action.
- **24 (gap).** An id pattern with a capture group silently changes what counts as served. Set-up's _id_pattern only
  checks that the pattern compiles. plan.REQ_LINE wraps it as ^...(%s)\b(.*)$, so the owner's group becomes group 2,
  and served() reads the group's digits instead of the rest of the line. PRJ-(\d+), a very natural thing to type,
  flips PRJ-101 and PRJ-103 (done in their document) to not served with no message, while PRJ-[0-9]+ gives the right
  answer. Reached through the set-up prompt then adopt. Reproduction runs and exits 1.
- **23 (gap).** Cron with day names costed at 0 runs and 0 Actions minutes. MON-FRI is valid GitHub cron.
  cron_runs_per_month (setup.py:70-82) swallows the ValueError and returns 0 ('0 when it cannot be read' in its
  docstring), but doctor prints 'about 0 runs a month, at least 0 Actions minutes' as if it were a cost. Reached
  through doctor, a real entry. The cost is understated as zero instead of reported as unreadable. Reproduction runs
  and exits 1.

## Builder 6 (adoption, marks)

- **8 (blocker).** Default checks_on=runner: a secret in an observed factory change is invisible; the page says
  'would have passed'. Reproduced (exit 1). In mergejob.observed() the verdict uses only the grader's reason.
  Runner-posted factory/scan failure is never read, and adopt._found_now only reads 'privacy scan' text from the
  machine's observation. So with the default checks_on=runner the page says 'would have passed' and raises no
  finding for a secret. That contradicts the PRD (observe mode: the gate reports what it would do). Reached through
  runner tick, machine pass and page.
- **22 (gap).** Old merge queue using github.event.label.name == 'x' is not found, and cut-over passes step 1.
  find_old_queue (wizard.py:767) matches only labels.*.name, '...' and label == '...'. The very common idiom
  github.event.label.name == 'ship-it' is missed, so set-up prints no queue line and old_queue_label stays empty.
  The wizard's docs say the old queue is found in the workflows, shown and confirmed. The prompt does default to
  empty, so an attentive owner could type it, and the cut-over wording does say no label was named. Still, detection
  of a mainstream idiom fails silently and step 1 reads as done while PR #1 holds ship-it. Reproduction runs and
  exits 1.
- **25 (gap).** An approved change merged by the old queue while observing is reported as merged 'without the
  factory's approval'. Reproduced (exit 1). adopt.merged_without_approval keys only on a factory/review success
  status, and observe mode never posts one. The owner and checker approved the exact head, yet the page item says
  'nobody the factory trusts approved this version'. That is false, and the owner is asked to press 'handled' for
  every old-queue landing. This breaks PRD point 19 (say what happened accurately).
- **26 (gap).** After the owner withdraws an approval, the page still counts '1 approved change ready; lands after
  the cut-over'. Reproduced (exit 1) in both modes. The factory/merge 'ready' status is posted once (post_once) and
  never retracted. In observe the pass returns early on 'observed on this head and this main', so approvals are not
  re-read. In enforce the pass says 'waiting for approvals' while the page keeps counting the change as ready. PRD
  point 13 says status is computed from GitHub. The page is wrong about what the owner approved. Dismissal on the
  same head is a real owner action.
- **27 (gap).** Marking a secret finding 'handled' hides a different secret that a later head of the same change
  adds. Reproduced (exit 1). Findings are keyed 'pr<N>' and the handled set holds that key, so a new head with
  another secret raises no owner item. The code in _landed_hits states the intent that a later change with another
  secret is not covered by an earlier handling, and other items carry a per-version key. Only the soft 'Observing
  only ... Nothing to do' line remains. Reached through machine pass and page with checks_on machine.
- **28 (gap).** Observing: one failing change gets a new identical comment and status every time main moves.
  Reproduced (exit 1): 9 identical comments on one PR over 8 main moves. observed() compares the whole description,
  which carries the main sha, and comments whenever it differs. The comment text omits main, so each one repeats the
  last. A busy old process makes every failing change collect a comment per landing. That is a log, not a plain
  message (PRD point 19).

## What the round could not show without a real run

Builder 8 folds these into the last section of the README, each with what the first real run must check;
duplicates of what is already there are merged.

- (new-setup) The plan chat (skills/flow plan-intake, plan-prd, plan-tasks) needs a real planning model. I wrote the
  plan files by hand and drove plan check, plan open, the checker review, approve-local, the machine pass and queue.
- (new-setup) Real mode starting an agent inside a container. Docker is installed here but has no daemon. The first
  real run must check that set-up, doctor and run agree about the sandbox, and that run refuses to start an agent
  when the container tool does not answer. See real_mode_claims_sandbox_when_docker_is_down.py for the contradictory
  doctor and page lines.
- (new-setup) Relay socket path length. The relay puts its socket under tempfile.mkdtemp(), which follows TMPDIR.
  With my long TMPDIR, run printed '#502 error: OSError: AF_UNIX path too long' and the card sat unexplained. Check
  on a Mac with a long TMPDIR or an unusual project location.
- (new-setup) Everything that needs real GitHub: branch protection and the restriction to the merging account, the
  settings pull request landing, labels and the page issue being made once, the review binding to the exact head,
  rate limits, and the health measures on a fresh plan pull request (the fake PRs have no age or size, so
  open_prs_over_2_days and prs_over_400_lines showed 1 on a minutes-old plan pull request). Also whether GitHub
  accepts an owner or repo string with a space, which set-up accepted (repo 'acme/led gerly').
- (new-setup) Sign-in probe. doctor's 'signed in' check starts the model tool. My first doctor run reached a real
  claude binary on this machine before I put stand-ins first on PATH. That broke my rule against starting a real
  model tool. It used HOME=WORK/home and the proxy to a dead port, and I ran nothing real after it. A real run
  should confirm that a signed-out tool exits non-zero.
- (new-setup) Real tokens and merge identity. The harness gives each role its login by token variable name, so token
  scopes, the merge account, and an agent holding its own token were not exercised.
- (new-setup) Whether a real hostname word of 4 or more letters also trips the 'name' scan. The scan adds the
  computer's host name to its private terms; this host is 'vm', so only the git user.name case was shown.
- (new-build) Secret scan breadth: with gitleaks absent, the built-in scanner passed a SendGrid key, a Slack webhook
  URL, a Mailgun key, Twilio positional credentials, a base64 token, an opaque bearer header and a split string
  (repro/e24_secret_shapes.py). README item 11 already lists this. The first real run must check gitleaks is
  installed on the machine that lands work, that it honours secret_scanner there, and that GitHub push protection is
  on.
- (new-build) Isolation of PR code during grading: this audit ran with the wrapper set to a plain 'env', so it could
  not show whether a build can leave a background process behind after the grade, or whether a hanging acceptance
  test is killed with its whole process group. The first real run must check the container wrapper, the grade
  timeout (exit 124), and orphaned processes after a timed-out grade.
- (new-build) Whether a real builder can resolve a merge conflict. The merge job says 'rebase onto main', the hook
  blocks every force push, and a plain push after a rebase is rejected. The stand-in agents cannot rebase, so the
  first real run must see what a real builder does and whether the halt in e23 happens in practice.
- (new-build) The wording of real usage-limit, sign-in and network failures from the Claude Code and Codex tools.
  wait_patterns are regexes on the last lines of agent output, so the first real run must check that real limit
  messages match, and that ordinary task output does not (e6 shows a false match).
- (new-build) Whether the real approval buttons, signing function and approve_url work together. The walk's settings
  have a public key but no approve_url, and then neither the button nor approve-local can approve, so the page says
  to run set-up again. The first real run must press a real button on a real page.
- (new-build) Branch protection and the merge restriction on real GitHub: strict up-to-date, the dismissal of stale
  reviews, and who may merge. The in-memory GitHub only imitates these.
- (new-build) A real planning model's behaviour on a risk-labelled card and on wave_task. The stand-in spec writer
  omits wave_task and risk exactly as a careless model might (e12b, e27), so the first real run must check what a
  real spec writer writes for both.
- (new-build) Real clock and deadline behaviour. The wait deadline (12 hours) and the machine's 'main failing since'
  text were exercised only with a fixed FACTORY_NOW. The first real run must read the page's times against a real
  clock.
- (new-build) A real hidden-check folder on a second computer (sync, permissions, a check that never ends). The walk
  only copies a folder on one computer.
- (new-owner) Real deploy commands (staging_cmd, production_cmd, rollback_cmd, running_cmd) run twice without harm
  after a lost reply, and running_cmd reads the live version straight after a deploy. Here the hosting was a shell
  script and a flag file.
- (new-owner) A rollback drill on a real host with a deploy that really takes longer than rollback_minutes. A clock
  jump stood in for the slow deploy (f04).
- (new-owner) A real secret store: that each release step gets only its own environment's secrets, and that store
  errors never reach the page. Here secret_cmd was a script, and the missing-secret text reached only the commit
  status (f07).
- (new-owner) Real GitHub's limit on statuses per version. Staging, production and rollback events each add a
  status, so a version released and rolled back many times could hit it.
- (new-owner) Real signing of promote records through the approval function with approval_public_key. Everything
  here ran on the practice and local path with unsigned records.
- (new-owner) The cloud machine's timer, idle exit and switch-off. A kill in the middle of a deploy (f02) is only
  simulated by an exception. A real run must check what the page shows after a real switch-off during
  production_cmd.
- (new-owner) A real hot fix on production, then a squash merge to main (f03). A real run must check how `prod` is
  meant to be reset, because a squash never makes prod an ancestor of main.
- (new-owner) The real chat or e-mail command behind summary_cmd and its failure modes (f09). Only a stand-in script
  exited 1.
- (new-owner) Lessons proposed and approved end to end (factory learn, then the lessons pull request, then the
  owner's approval). The proposal logic is covered by the kit's own tests; I did not drive it to a landed lessons
  file.
- (new-owner) The adopt-mode 'secret found' first item (first in the page order). It needs a half-built real
  project, so I could not show the secret, main, release, quiet, held order with all five present at once. I checked
  main, release and quiet together, and each pair in turn.
- (new-owner) Real concurrency: two machine passes on two computers, or the machine pass beside a runner tick,
  writing one page issue and one approval store.
- (half-adopt) doctor sends one real test request to each model tool. Before I put stand-in tools first on PATH, one
  doctor run started the real `claude` binary present on this computer (no network, HOME inside WORK). Disclosed as
  a breach of the no-real-tool rule; every later run used stand-ins. The first real run must check that a signed-out
  tool exits non-zero.
- (half-adopt) install writes 18 skills into the user-wide folder (the user-wide skills folder, ~/.codex) on an
  adopted project. That folder is shared by every project on the computer. Check on a real computer that another
  project's skills are not disturbed.
- (half-adopt) A set-up run again after an interrupted publish, when the branch already holds every file: the in-
  memory origin's put_file raised a raw CalledProcessError (an empty commit). Check what real GitHub's contents PUT
  does with identical content, and whether the kit's re-put ends in a clear message and not a traceback.
- (half-adopt) The settings pull request opened by the builder account must run the old CI matrix jobs 'test (3.9)'
  and 'test (3.12)' and meet the old rule of one approving review. The in-memory GitHub only models required
  contexts. Check that a bot-opened PR triggers the matrix and that the owner can merge it through the old process.
- (half-adopt) A real flaky test (one run in ten) is not caught by adopt's two runs. Gitleaks and GitHub push
  protection were not installed here, so what they add over the built-in scan is untested.
- (half-adopt) Real GitHub: whether the old queue's 'labeled' event fires on a label the factory removes with
  remove_label, and the real timing of the old queue's last run for cut-over step 2.
- (half-observe) Label case: the kit compares old_queue_label exactly (frozen, own_label_off, withdraw_label). Check
  on the real repository whether the label GitHub reports has the same spelling as the workflow's condition, which
  GitHub matches case-insensitively. If wrong, cut-over step 1 passes while a change still carries the old queue's
  label.
- (half-observe) Old agent logins as name[bot] versus plain names (cut-over step 3 and the leftovers list).
- (half-observe) marks.write edits the first matching comment in place, and the cut-over and findings marks are
  believed from both the runner and the merger account. On real GitHub, check that the account that writes can edit
  a mark the other account posted first. The in-memory edit_comment lets anyone edit anyone's comment.
- (half-observe) An old agent's pull request with a secret is never scanned (the machine skips every pull request
  the factory did not create). Check what the old process's own scanning does with it. A secret already in old
  history at adoption is never reported by adopt or the page: only text landing after the first pass is scanned.
- (half-observe) An old stale branch named task/<n> with no open pull request is not refused by
  refuse_foreign_branch. Check what the real agent's push does to it (fast-forward refusal or overwrite).
- (half-observe) Real branch protection with a matrix job: the required check names 'test (3.9)' and 'test (3.12)'
  against the contexts cut-over step 6 compares, and rulesets in place of classic protection.
- (half-observe) Whether the old queue merges the current head after a label event, and the timing between the
  factory taking the label off a changed head and the old queue acting on it (withdraw_label runs once per pass).
- (half-observe) Real workflow-run names and head_sha for runs triggered by a label or a schedule (cut-over step 2).
  My finding on older shas depends on the real head_sha filter behaving as the API documents.
- (half-observe) Real GitHub gives created_at, additions and deletions on pull requests. The in-memory GitHub omits
  them, so health's open_prs_over_2_days and prs_over_400_lines showed false 'over limit' readings here. I did not
  count those as findings.
- (half-observe) A plan check that follows a symlink: docs/plan/requirement.md as a symlink to a file outside the
  project was read by the machine's own process (the plan check said 'unknown requirement'). Real mode runs the
  grade inside a container, but the plan check ran in the machine process in this run. I could not show any content
  leaking into a comment, so check once what the real machine's plan check prints from such a file.
- (half-cutover) Rulesets instead of classic branch protection: gh.protection reads only the classic endpoint, so a
  ruleset-protected main reads as None. Step 6 then passes (`prot or {}`) and step 8 says 'not protected'. The first
  real run must check which shape the project uses and that the matrix check names appear in both the contexts list
  and the checks list.
- (half-cutover) Step 2 (old queue's last run finished) matches a run by its `name` or the basename of its `path`.
  With `path` absent and a display name that differs from the file name ('Merge Queue' vs merge-queue.yml), the
  stand-in passes while a run is in progress. The first real run must check that the real run object carries `path`,
  which `name` it reports, and that a run triggered by a label reports the PR head as `head_sha`.
- (half-cutover) A run still in progress on a head that no open PR carries any more (the queue is merging that PR)
  is not seen by step 2. Check on a real queue run whether one can outlive its PR's closing.
- (half-cutover) Whether real GitHub reports the cut-over's settings change as conflicting when the owner edits the
  neighbouring `services` line by hand (settings_pr_goes_stale.py); the stand-in uses git's own squash merge.
- (half-cutover) Whether an administrator can still merge the settings change and the --back/retire changes after
  protect (enforce_admins true, merging restricted to the merge account), and which administrator path edits the
  protection first. Needed to confirm undo_change_unlandable.py in a real account.
- (half-cutover) Whether the merge account's token can read branch protection at all (GitHub needs Administration
  read). If it cannot, protection_unreadable.py is the normal state during the cut-over, not a rare error.
- (half-cutover) CODEOWNERS is written with '@' plus the owner's approval name (a page name, not a GitHub login),
  with require_code_owner_reviews on. Check that a change touching .github/ or .factory/ can still be approved and
  merged in a real repository (README item 28 already lists this).
- (half-cutover) The old queue's workflow stays on main after the cut-over. Check what a later 'ready-to-land' label
  on an old PR does in real Actions: which token the old workflow merges as, and that main's protection refuses it.
- (half-cutover) A secret inside an old agent's or a person's open pull request is never scanned (the machine skips
  PRs the factory did not create). Check what the old process's own scanning does with it. Stand-in only: adopt did
  not copy the string from commit messages or PR titles into as-is.json, the page or the settings change.
- (half-cutover) The old nightly scheduled workflow after the cut-over: which account it runs as, and whether it
  keeps working against the factory's protection. Not shown without real Actions.
- (half-cutover) The first real release (staging_cmd, verify_cmd, production_cmd) ran correctly against shell-script
  stand-ins only. Check it with the real hosting commands and the real prod ref, especially the fail-closed 'may
  have changed data' path on a first release over a project that has a migrations folder.
- (half-cutover) Flaky project test on main: it was only run with a stand-in. The first real run must check whether
  the machine's two-run 'main red' rule opens a card for a real flaky test, and how often.
- (tree-names) required_checks / status_creators in merge_mode job: the merge job (mergejob.py) never reads them;
  only flow.checks_state (runner) and branch protection do. Whether protection really enforces required_checks on a
  live repo cannot be shown on the in-memory GitHub; the first real run must confirm a red required check blocks a
  merge.
- (tree-names) secret_scanner: leaks.engine reads it, but the real gitleaks binary and its effect on the checks
  machine were not exercised.
- (tree-names) Process note, not a kit fault: I ran `factory doctor` once in a throwaway project. It invoked the
  installed `claude` binary with a one-line sign-in test, which the brief forbids. The proxy was dead, so nothing
  reached a host. I did not run it again.
- (tree-names) Process note: a grep for secret_scanner printed one line of docs/program/BUILD-W17.md. I did not use
  it.
- (tree-names) Process note: baseline `python3 tests/fast.py` failed 4 tests (test_sandbox x3, test_real_guard x1)
  on this machine. A second run, with one dead branch removed, failed 20 (test_relay x14, test_sandbox x5,
  test_real_guard x1), none touching the changed code. These relay and sandbox tests look environment- or timing-
  sensitive (loopback sockets with the proxy variables set). I did not investigate, so treat that suite's result on
  a real machine as untested.
- (tree-names) Unreached code in modules that tests run only in a child process (relay.py, relay_client.py, hook.py,
  github.py, fragments.py, factory.py) could not be proven by my in-process line tracer, so no dead-code verdict is
  given for them.
- (tree-names) sandbox.runtime validity (container runtime presence, image) and the real-mode refusal path need a
  real docker or podman.
- (tree-process) Whether `doctor`'s one test request really tells a signed-in model tool from a signed-out one
  (README item 1). In this audit doctor started the installed real `claude` and reported 'signed in', so the check
  cannot be shown offline. Doctor builds the tool's environment from an allowlist that drops the proxy variables, so
  my network block did not apply.
- (tree-process) Whether the relay and sandbox unix-socket path limit is reached on a real owner's computer. A
  198-character TMPDIR fails; I had no short TMPDIR inside my work folder to run a positive control.
- (tree-process) Whether the settings pull request opened by set-up really carries a .gitignore. Nothing in the code
  path writes one except `factory init --apply`; a real GitHub run would confirm the set-up pull request has none.
- (tree-process) Whether a retry of set-up after a real GitHub or network failure behaves as the interactive default
  suggests: it flips logins_in from machine to config silently. Only the answers-file path was run here.
- (tree-process) Codex's own sign-in location when CODEX_HOME is set: whether a Codex agent started with the
  allowlisted environment (no CODEX_HOME) reads a different folder than `install` wrote the skills to, and whether
  it finds its sign-in.
- (tree-process) Whether an owner who approves while `machine --loop` has idle-exited sees any sign on the real page
  that nothing will land (checks_on: runner). The page mark and the heartbeat were exercised on the in-memory GitHub
  only.
- (tree-process) Claim that a Codex reviewer on the practice path is unguarded: the adapter reports no pre-tool
  hook, but what a real Codex run can do under practice mode only a real run shows.

## Found while fixing

W18-57 to W18-76 were found while fixing the lines above (by the reviewers, the auditor and the builders), and until now
were written only in commit messages. One row each: what was wrong, and the test that holds the fix (the test the fix's
commit adds or changes, in `tests/`). Where no test is named, none was found.

| Id | What was wrong | Test that holds it |
|---|---|---|
| W18-57 | A reading command could reach the run records or the approvals folder by a path from the agent's folder, or by a glob (`rec*`, `rec[o]rds`, `appr?vals`) that the shell expands later. | `test_hook.py::test_a_reading_command_may_not_name_the_records_or_the_approvals_folder` |
| W18-58 | The skills that say "every job" (evidence, small, memory) were carried by only some roles. | `test_flow_skills.py::test_a_skill_that_says_every_job_is_in_every_roles_list_and_no_other_claims_it` |
| W18-59 a | A misspelt `lander` had no test that the machine pass merges nothing and that `protect` calls GitHub for nothing. | `test_w18_gaps.py::test_the_machine_pass_merges_nothing_when_main_holds_a_misspelt_lander`, `test_protect_makes_no_call_to_github_when_the_lander_is_misspelt` |
| W18-59 b | The build stage and the merge job refused one model family in different words, and nothing held it. | `test_w18_gaps.py::test_the_build_stage_refuses_in_the_same_words_when_the_merge_job_asks_for_two_looks` |
| W18-59 c | An import whose name is put together at run time was not held as refused on its own. | `test_mergejob.py::test_an_import_whose_name_is_put_together_at_run_time_is_refused_on_its_own` |
| W18-59 e | A card a person opened could start its build while a live card held overlapping paths. | `test_w18_gaps.py::test_the_card_waits_naming_the_other_and_builds_once_the_other_is_gone`, `test_the_hold_ends_by_itself_when_the_other_card_closes`, `test_two_cards_that_have_not_begun_never_hold_on_each_other` |
| W18-60 | A new checks machine had no hidden-checks folder, so every grade stopped and the owner saw only "not run". | `test_w18_hidden_folder.py::test_a_missing_folder_is_told_and_a_present_one_says_how_many_checks_it_holds`, `test_the_command_makes_the_folder_closed_to_others_and_leaves_one_that_is_there`, `test_a_missing_folder_is_one_roadblock_with_the_command_and_a_present_one_is_none`, `test_doctor_prints_that_line`, `test_the_cloud_template_makes_the_folder_empty_and_closed_before_the_loop_starts`, `test_a_missing_folder_is_not_run_and_an_empty_one_has_no_hidden_checks` |
| W18-61 | After adoption moved, the import sorter could put a kit import above `import _paths`, and a test file then failed when imported alone. | `test_import_order.py::test_every_test_file_puts_scripts_on_the_path_first`, `test_a_file_that_imports_the_kit_first_is_caught_and_the_right_order_is_not` |
| W18-62 | The threat model did not say the two practice-guard gaps that stay open (a path joined from pieces, a helper script the agent writes and runs). | `test_w17_expansion.py::test_the_threat_model_names_the_forms_the_guard_does_not_stop` |
| W18-63 | The glob matcher backtracked without limit (a task path with eight `**/` names took ten seconds), and read a `**` inside a name as staying in one name. | `test_w18_glob.py::test_the_matcher_never_differs_from_the_regular_expression_it_replaced`, `test_the_core_and_the_code_reader_answer_every_case_the_same`, `test_the_write_hook`, `test_the_merge_jobs_scope`, `test_the_risk_paths_of_a_small_card`, `test_the_code_readers_own_matcher` |
| W18-64 | Published documents (the change log, the threat model, the design record) named build ticket ids. | `test_published_words.py::test_no_published_document_names_a_build_ticket`, `test_the_pattern_names_the_three_styles` |
| W18-65 | The hook honoured a `hook_rules` value of `stop` that the settings check refuses. | `test_hook.py::test_a_rule_set_to_stop_is_refused_by_the_check_and_ignored_by_the_hook` |
| W18-66 | The core stood at 21,437 lines against its ceiling of 21,500, and no code in it was dead or repeated. The kit maintainers' own tools (change notes, flow table, publish check) moved into `scripts/kitkeeping/`. | `test_ceilings.py::test_each_folder_stays_within_the_ceiling_contributing_states_for_it`, `test_audit_a3.py::test_no_module_of_a_package_beside_the_core_is_reached_by_nothing` |
| W18-67 | The code map's folder (`.factory/state/`) was not ignored, so an agent's `git add -A` could commit it and stop every later map build. | `test_setup.py::test_init_keeps_every_machine_file_out_of_git_add_all`, `test_the_held_files_are_one_for_each_line_of_the_list` |
| W18-68 | The threat model did not say that, in practice mode, a script the agent writes can forge an approval record on the owner's computer. | `test_attacks_mode.py::test_a_script_that_writes_an_approval_record_is_not_stopped_but_the_plain_write_is` |
| W18-69 | Fast-set test processes shared one temporary folder, so they could see each other's files. | `test_w18_69_own_tmp.py::test_the_processes_of_one_run_get_different_folders_under_the_scratch_folder`, `test_two_concurrent_processes_do_not_see_each_others_files` |
| W18-70 | The fast set's last line read "ok" when the change notes had not been checked (no `origin/main`); the publishing steps and decision lines were not in plain words; the learnings page named a private project's stack. | `test_suite_split.py::test_the_closing_line_says_in_capitals_when_the_change_notes_were_not_checked`, `test_published_words.py::test_the_publishing_steps_name_the_cleaning_and_the_cleaned_text_is_clean_and_current` (no named test found for the learnings page's stack) |
| W18-71 | Help texts named settings or words an owner would have to look up, and `health` had none. | `test_help_texts.py::test_no_help_names_a_setting_or_uses_a_word_the_owner_would_have_to_look_up` |
| W18-72 | The fast set was slow; it now runs in memory with two more workers than cores. | no named test found |
| W18-73 | A branch or file name with backticks could close the code fence of the merge job's "grader failed" comment, and the merger account then posted a live mention or link; other posting sites had the same flaw. | `test_w18_b7.py::test_a_task_change_with_hostile_names_in_the_log_gets_a_comment_that_says_nothing_live`, `test_every_other_place_that_posts_a_name_from_a_change_says_it_safely` |
| W18-74 | A pass of the page, the runner or the merge job read what one commit holds from git over a hundred times. | `test_w18_74_pass_memo.py::test_one_page_pass_starts_few_git_processes_and_the_settings_are_read_once`, `test_without_the_memo_the_same_pass_starts_many_more`, `test_the_memo_does_not_outlive_its_pass_a_pass_after_main_moved_reads_the_new_settings`, `test_a_fetch_inside_a_pass_forgets_what_was_read`, `test_the_contents_read_after_a_fetch_inside_a_pass_are_those_of_the_new_commit`, `test_a_local_branch_name_is_never_kept`, `test_threads_reading_and_forgetting_inside_one_pass_never_break_the_memo`, `test_a_key_forgotten_the_moment_after_it_is_kept_is_still_answered` |
| W18-75 | Comments and docstrings named the people of the build and labelled tests by the wave that wrote them. | `test_published_words.py::test_no_comment_or_docstring_names_one` |
| W18-76 | Only the core's size ceiling was stated in CONTRIBUTING and compared with main's; the packages beside it were constants in tests, and "may only fall" was unenforced for them. | `test_ceilings.py::test_each_folder_stays_within_the_ceiling_contributing_states_for_it`, `test_no_ceiling_is_higher_than_the_one_main_states`, `test_raising_any_one_ceiling_by_a_line_without_main_agreeing_is_refused`, `test_a_decision_line_missing_a_name_a_time_or_a_reason_is_refused`, `test_the_core_number_main_states_in_the_older_words_is_still_the_one_that_binds`, `test_a_ceiling_stated_twice_is_refused_and_a_package_in_a_subfolder_is_counted` |
