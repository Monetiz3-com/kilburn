# Wave 17: what the trial go-ahead round found

This is a plan, as of 26 November 2026, for wave 17 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Sixteen fresh agents, none of whom had seen an earlier report, took a frozen copy of the kit (commit `e3fa10b`) and
drove it as a real owner would, with the network blocked: three through a new, complex project, three through a
half-built project being adopted, two through the whole tree. They tried 314 cases. 177 worked. They reported 122
findings; a second agent tried to refute each one, and 76 stood: 9 blockers, 51 gaps, 16 small ones. They are all
here, in the words of the agent that confirmed them.

This round does not count towards the go-ahead: it ran while reviews were still open, to find faults early.

**How a builder closes a line.** First run it on the head: some were fixed between the frozen copy and now. If it no
longer happens, say which commit and which test holds it. If it does, write the attack as a test through the real
path, see it fail, fix it, and state the line whose removal fails the test. One push per line. Where two lines are
one fault, fix it once and say so.

**Rulings that go with the lines.**

- Settings that are mistyped or of the wrong kind are one family (17, 22, 38, 40, 50, 60, 65, 74): one check, in
  the one place settings are judged, of every setting's kind and allowed values; doctor says the problem in one
  line; no command ever shows a traceback for a bad setting.
- A forged mark by an agent's account (5, 6, 37) is the rule already made: a mark is believed only from the account
  that makes it.
- The order of the cut-over's last two steps is changed (41): the factory becomes the lander first, through the
  settings change the cut-over opens, and main is protected for it second.
- `merge-job --clear` lifts a halt, so it is an owner's command like the others (9).


## Builder 1 (flow, runner, merge job, guard, queue)

- **2 (blocker).** The urgent card that fixes a red main cannot land its own spec while main is red. Reproduced
  (exit 1) on my own copy. The machine opens the urgent 'Fixes: main' card and its spec PR (body 'Task: 500.s') is
  held 'not run: main red'. mergejob.repairs_main (mergejob.py:1818) requires the Task line to be all digits, so the
  '.s' spec PR is never exempted, even though its docstring calls the card's change 'the one change that is graded
  and landed while main is red'. The card stays in stage/spec and main stays red. The path is the real one (machine
  pass, urgent card opened by selfreport.main_red). Existing tests only cover the runner choosing the fixer card,
  not its spec PR landing.
- **9 (blocker).** An agent can lift the merge halt: merge-job --clear is not owner-only. Reran in my copy. With
  FACTORY_AGENT_RUN=1 resume is refused but merge-job --clear exits 0, deletes the halt file, and hook.check allows
  the command. hook.OWNER_ONLY omits it, while factory.py help and common.py say a person clears the halt. A builder
  agent can restart landings after the tree-mismatch stop.
- **48 (gap).** Hook and merge job read path settings differently (leading ./, comma in a path). Both reproductions
  run and exit 1. hook.glob_re strips './' and mergejob.glob_re does not, so the hook blocks an acceptance-test edit
  that the machine then lands. A task path containing a comma passes task-lint and merges, but the builder hook
  splits it on ',' and refuses the write. Real entries, rare set-ups, but two readings of one setting.
- **49 (gap).** risk_labels is read by the machine but not in RULE_KEYS. Reproduced. The RULE_KEYS comment says keys
  the merge job reads come from main, yet mergejob.py:331 and :367 read cfg['risk_labels'], which rules_config takes
  from the local file. A local [] makes the machine count no label as risky while risk_policy stays pinned.
- **51 (gap).** Token-variable rule written four times with four word lists. Reproduced through hook.check. It
  blocks echo $DB_PASSWD but allows os.environ['DB_PASSWD'], and the classifier allows both. The word lists really
  differ (hook.py:69 vs :72, classifier.py, review.py). This is a guard that lets a credential read through a twin
  spelling.
- **61 (nit).** factory queue run twice at once opens a duplicate card. The read-then-create without a lock is real:
  factory.py:341 takes no lock and mergejob also calls queue.run. But the repro calls q.run directly in two threads
  and adds a 0.3 s delay to create_issue. The real race window is only the API latency between listing the cards and
  creating the issue, so it is unlikely. I confirm the missing guard but keep the severity low.
- **69 (nit).** Runner and merge job disagree on who must review a risk/spend card. Reproduced. SETTINGS.md says
  risk_labels cards need reviewer2, but the machine lands spend on the owner's approval alone, per the risk_policy
  row (spend: owner). The runner still asks for reviewer2. The disagreement goes in the stricter, safe direction, so
  the cost is an unneeded second review and a page that asks for it.
- **70 (nit).** Dead code with a living twin: agents.runtime, approvals.review_counts, Adapter.alive. Reproduction
  runs and shows no callers in scripts/ for any of the three. Only tests use them. No behaviour is wrong.

## Builder 2 (page, release, machine, cut-over)

- **3 (blocker).** A transient staging failure pauses landings for ever, and the page offers no choice. Reproduced
  on a fresh copy (exit 1). release.staging() never re-runs a version that already has a staging status, and
  paused() holds landings while the newest main version has a failed status. mergejob.machine_once sets stop=held,
  so landing and queue.run are skipped, and the factory itself cannot create the 'later version' that is meant to
  clear the pause. The only way out is someone pushing to main outside the factory. The page tells the owner the
  card 'carries on by itself' and offers no press. The kit's own test only clears the pause by committing a later
  version directly. A verify blip or a lagging read-back is a realistic cause.
- **21 (gap).** Machine interrupted after prod is pushed: prod moves with no production status, and the page says
  'nothing to do'. Reproduced (exit 1). release.promote pushes prod before running any step and before writing any
  status. An OSError such as a full disk in tempfile.mkdtemp inside run_at, or a FactoryError from git worktree add,
  escapes promote. machine_once catches it only as a 'release: ...' line. The next pass refuses the record because
  it would move prod backwards or not at all. No production status exists, so the page shows no release and no
  choice. The only note is 'earlier press not used ... nothing to do'. The repro mocks failed_steps to raise
  OSError, but the same exceptions are reachable through run_at.
- **23 (gap).** The status page issue body says 'Waiting for the owner: nothing' while a halt, a release, or a
  failed-release choice waits. Reproduced (exit 1). FIRST_HOUR.md says the page is the page_issue and that its first
  lines say what is stopped and why, then what waits for the owner. page.py builds the issue body's owner list only
  from cards, plans, asks and held notes. Halt and release items exist only in page.json and the HTML page. health's
  merge_job_halted is also excluded from roadblocks on the grounds that it is an item. A halted lander is therefore
  invisible in the issue body, and in practice mode (no buttons) a release waiting for promote is never shown
  either.
- **24 (gap).** A second halt with the same reason can never be lifted from the page. Reproduced (exit 1). The hook
  writes the halt file as {reason, role} with no time (hook.py:1062). decisions.halt_items derives the item version
  from a hash of the name and that text, so a repeat halt for the same rule has the identical item and version.
  approvals.read treats the owner's new press as 'already applied' because the ledger already holds it, and silently
  drops it. The team stays halted while the page keeps offering the same button. Only the `factory resume` command
  works.
- **25 (gap).** The same dead decision key makes 'Try again' and 'Drop' work only once per stuck release. Reproduced
  (exit 1). The choice item is release/<sha>/choice, its version is the sha, and the value is fixed. After the first
  retry the record is in the applied ledger. A second Try again, pressed after the fault is fixed, has the same key
  and is dropped as 'already applied'. Production commands ran only twice (initial release plus the first retry).
  The same mechanism applies to drop. The page keeps showing the identical offer with no note.
- **26 (gap).** After a second identical rollback the version can never be released again, and nothing says so.
  Reproduced (exit 1). release.post goes through status_held, which skips an identical status. The second 'rolled
  back: verify failed' on the same version is never written, so rollbacks() still counts 1 and the offered item
  stays release/<v>/1. The /1 record was already applied in the second attempt, so a third press is ignored. Prod
  stays unmoved and the offer unchanged. release.py's header says each rollback needs a new record carrying the
  rollback count, which this breaks on the second repeat.
- **27 (gap).** `factory machine --loop` exits on garbled settings, though the page promises the next pass starts on
  its own. Reproduced (exit 1). The loop's header says it stops only after three passes in a row end in the same
  error. A garbled main config makes machine_once raise FactoryError after posting the stopped page that says 'the
  next pass starts on its own'. machine.loop has no try/except, so it exits at the first pass, unlike runner.loop,
  which survives any tick error with backoff. The page's promise is false for the documented first-hour process. It
  is narrower than it looks, because the bad settings must come from outside the factory, and a supervisor or a
  cron-run --once would restart the loop.
- **30 (gap).** The web page and the daily summary say nothing waits while the page issue tells the owner to act.
  Reproduced. page.build passes queue.unwritten() and adopt_matters/adopt_findings (unstable gate) into render() for
  the issue body, but the `data` dict that feeds page.json, index.html and the summary does not carry them;
  render_html prints 'Nothing waits for you' and summary says 'nothing waits'. The three outputs come from one build
  and contradict each other for an owner action (write the plan) and a warning (unstable gate). Real entries: `page
  --out`, `summary`.
- **39 (gap).** --back leaves a stale 'held' claim on the page and the next pass hands the change to the old queue.
  Reran it. After --back the page still says '1 change held: the cut-over is at step 1' while the next pass labels
  the change for the old queue, and the old 'held:' merge mark is never replaced. Reached through cutover --back,
  the machine pass and the page.
- **41 (gap).** Step 8 (set lander: factory on main) cannot be landed by anyone once step 7 has protected main.
  Reran it with merge_mode job, which is a documented mode and the repo_helpers default. The machine skips the
  owner's settings PR, the owner is refused ('Pushes to main are restricted') and the merge account lacks
  factory/grader. No document gives a way through. It does not arise in merge_mode person.
- **42 (gap).** The maintenance card asks for changes no factory build may make. Reran it. retire_card asks to
  delete the workflow file and edit .factory/config.json, but a build for it is refused: '.factory/config.json is
  not changeable by a behaviour task'. The kit's own card cannot be completed through the factory.
- **43 (gap).** --back after the hand-over says the old process lands again, but main stays protected for the
  factory alone. Reran it. The page says the old process lands again, while the old queue's merge is refused under
  the factory's protection. The command's own WAY_BACK text says to put the old checks back, but the page and
  machine never mention it.
- **44 (gap).** Step 2 only looks at runs on main's head commit. Reran it. cutover.finished calls
  gh.workflow_runs(main_sha) only, and the old queue workflow in the harness runs on pull_request labeled. GitHub's
  head_sha for that event is the PR head, so a live run there is never asked for. The code path is clear even though
  GitHub's real head_sha is not checked here.
- **45 (gap).** Step 1 skips the factory's own changes, including ones the machine labelled for the old queue. Reran
  it. The machine labels an approved factory PR ready-to-merge before the cut-over, and step 1 then records 'the old
  queue is frozen: no change carries its label' with that PR still carrying it. The old queue will then land it
  after the freeze, so the step's own claim is false.
- **47 (gap).** Page and card tell the owner to 'merge it' for a person's leftover pull request that no one can
  merge. Reran it with merge_mode job. The page says 'merge it, update it or close it', but the owner's merge is
  refused: 'Pushes to main are restricted'. The 'merge it' choice does not exist under the protection the cut-over
  itself applied. It does not arise in merge_mode person.
- **64 (nit).** The daily summary counts only cards, releases and halts as 'Waiting for you'. Reproduced (exit 1).
  The summary docstring says everything that waits for the owner counts (cards, plans, lessons, releases, choices).
  The code filters waiting items to release and halt only, so main/again, hold, finding and merged items are not
  counted. 'Waiting for you: 0' is printed while the page offers a press. If only a hold, finding or merged item
  waits and nothing else is new, no summary is sent at all. The effect is small because main failures still appear
  as 'Look first'.

## Builder 3 (set-up, plan, install, documents)

- **1 (blocker).** install leaves untracked skill folders and plan open refuses (FIRST_HOUR steps 6 then 7).
  Reproduced by following docs/FIRST_HOUR.md literally. After install for both tools, git status shows ?? .claude/,
  AGENTS.md and CLAUDE.md. plan check passes. plan open refuses: 'a plan pull request may change only its own files;
  also changed: .claude/skills/...'. The docs give no way to get past this. The refusal text hints at 'keep them for
  a change of their own', which is not a documented step.
- **4 (blocker).** After a failed or interrupted publish, re-running set-up says 'nothing to change' (exit 0) with
  no settings PR. Reproduced. publish() keeps page_issue in the working config before the PR is opened (keep(body)),
  then a GitHub failure leaves config on disk (clean_working_copy only runs when pr succeeded). On retry,
  wizard.run's early return fires because old_text==text, no files differ and page_issue is set, so it prints
  'nothing to change' and exits 0. The comment there ('a set-up not yet on GitHub goes on to publish') and the first
  page text ('run it again, and it carries on') show the intent is the opposite. Real entry (`setup`), realistic
  fault (a 502). Owner is stuck with a false success.
- **10 (gap).** A README that is only a heading deadlocks the first plan. The auditor's repro is broken:
  ready_world() defaults to a README with prose, so it never reaches the fault. I fixed it with
  ready_world(readme=False) and it reproduces. plan check refuses with 'the README says nothing about the product
  yet'. plan open opens card #4 and PR #5 anyway. The grade then fails, and putting README words on the plan branch
  is refused with 'README.md is outside the paths of task 4.p'. Putting the words in the working copy before plan
  open is also refused, because a plan PR may change only its own files. I could not test whether a separate owner
  PR could land the README. Protection has enforce_admins on and requires the grader status. I rate it gap, not
  blocker, because the owner can fix the README before set-up.
- **11 (gap).** Running set-up twice makes a second status page issue. Reproduced: issues #1 and #3 are both
  'Factory status page', and the settings PR names #3. Set-up removes its files from the working copy, so a second
  run before the settings PR is merged has no settings to read the page_issue from. That contradicts the rule that
  an issue named in the settings is kept, never made twice. The trigger is a re-run before merging, which is
  plausible but not the main path.
- **12 (gap).** Set-up accepts real work with no sandbox and never asks about the container. Reproduced: set-up
  exits 0 with mode real and no sandbox. wizard.py says real work must have a working sandbox before set-up
  finishes. sandbox.level() returns problem=False with only an 'info isolation: none' line when the runtime is none.
  The check set-up promises is therefore empty in exactly the default case. Docs say set-up checks the container
  works before it finishes. The refusal at run time is correct, so the harm is a late error.
- **13 (gap).** Every command after set-up says run set-up again while the settings wait in an unmerged PR.
  Reproduced through the README's 'How to start' (setup, then doctor). doctor prints 6 problems, 4 of them ending
  'Run set-up again and correct that answer', and none names pull request #3. FIRST_HOUR step 5 does say to merge
  the PR first, but the README quickstart omits that step and the remedy given is wrong.
- **16 (gap).** An interrupted plan open wipes the plan from the working copy and a rerun refuses. Reproduced with
  an injected connection reset on the pull-request call, a plausible real failure. The working copy is reverted to
  the template and git status is clean. The text survives only on branch task/4.p. The rerun refuses with 'nothing
  to open'. Card #4 is left with no PR. The error message says nothing about where the plan went.
- **19 (gap).** Task paths '../x' and '/etc/passwd' pass plan check and open a card. Reproduced. plan check says ok
  and the queue opens card #6. tasks.manifest_problems refuses the same paths with 'must be relative to the
  repository and stay inside it'. The card can then never pass the spec step, so plan check is looser than the check
  that comes later.
- **20 (gap).** CODEOWNERS is written with an e-mail address when the approver gives an email. Reproduced in the
  protect dry run: '/.github/ an e-mail address and '/.factory/ an e-mail address. CODEOWNERS takes an email
  address without the leading '@'. The approver prompt invites an email. Whether GitHub then blocks merges needs a
  real run, but the written token is invalid.
- **28 (gap).** Re-running set-up before the settings PR is merged creates a second status page issue. Reproduced
  against my own copy (2 page issues, #500 orphaned, labels made twice). Set-up supports a re-run with the settings
  PR open (publish.open_settings_pr says 'already open; updated N file(s)'), and QUICKSTART says it takes its files
  out of the working copy. The page_issue kept in the working config is therefore gone on run 2, and make_page_issue
  makes a new one. SETTINGS says an issue named in the settings is kept, never made twice. Reached through the real
  `setup` command.
- **29 (gap).** adopt leaves .factory/as-is.json untracked in the working copy, so the owner's git pull is refused
  after the settings PR merges. Reproduced: after the settings PR carrying the same file merges, `git pull` aborts
  with 'untracked working tree files would be overwritten'. Writing the file locally is documented for adopt, but
  the same file is also proposed in the PR (code comment: 'the facts reach main in the same pull request, not by
  hand'), and set-up/QUICKSTART explicitly take care that the later pull is not refused. adopt does not apply that
  care. Git's message names the file, so it is recoverable, hence gap.
- **32 (gap).** Set-up accepts an old agent account as the approving owner. Reproduced (exit 0, settings PR proposes
  owners=['claude-agent[bot]']). SETTINGS.md and PRD say owners are never an agent's account. wizard._owners_problem
  is given agents_now = the kit's own logins only; old_agent_accounts is asked earlier in the same interview (line
  ~297 vs ~417) but is not in the set. Real entry: `setup`.
- **46 (gap).** Set-up promises the old queue hand-over but never switches it on. Reran it. The wizard question says
  the factory hands approved work to the old queue by this label and writes lander old plus the label.
  old_queue_handover is never written by any code or documented, and defaults to False, so approved changes are
  never handed over.
- **62 (nit).** Answering '-' for the secret command leaves a permanent doctor PROBLEM. Reproduced. The prompt
  offers '-' if none yet, and doctor then reports a PROBLEM on every run when services are named. FIRST_HOUR says to
  work through PROBLEM lines until none remain, so that state cannot be reached. The problem line itself is
  defensible, since services need a secret command.
- **63 (nit).** plan check refuses a route parameter <name> as an unfinished marker. Reproduced. The UNFINISHED
  regex in plan.py line 36 matches any <...> that contains the word name, fill, describe or write. 'GET
  /products/<name>' is therefore refused. Rewording gets past it, so the harm is small.
- **72 (nit).** docs/SETTINGS.md gives parallel a default of 1; shipped default is 2. SETTINGS.md:28 says 1 and
  common.DEFAULTS['parallel'] is 2. Reproduction exits 1 and I checked both lines.
- **73 (nit).** docs/SETTINGS.md gives the wrong default for `parallel`. SETTINGS.md line 28 says the default is 1.
  load_config of an empty file gives 2. The repro exits 1.
- **75 (nit).** docs/CODEX.md contradicts the code about the pre-tool hook, classifier and sandbox. CODEX.md lines
  9, 22 and 23 say the hook, classifier and sandbox are not in place. hook.py, classifier.py and sandbox.py exist,
  and the Claude Code adapter has pretool_hook = True. The repro exits 1.
- **76 (nit).** QUICKSTART 'Next' tells the owner to do what set-up already did. Set-up already writes the codex and
  claude commands and require_two_families true. QUICKSTART 'Next' still says to replace the model commands and set
  require_two_families back to true. The repro exits 1.

## Builder 4 (walk, demo, the test sets)

- **52 (gap).** `factory demo` does not end with 'every step is done' and exits 1. Ran the demo in my copy: it ends
  '6 step(s) not done', exit 1. Steps 44, 45, 48, 52, 54 and 55 print 'waits for AD11/AD12/AD14/AD33'.
  docs/QUICKSTART.md says the demo ends with 'every step is done'. demo.py itself returns 1 while any step waits, so
  the document sentence is false today.
- **53 (gap).** The kit's own fast test set fails on a machine where `gh` is not signed in. Reproduction exits 1:
  with a not-signed-in gh stand-in, test_set_up_prints_the_one_command_to_store_a_secret_and_never_asks_for_it
  errors. The test runs set-up with no runner answer, so it calls the real gh. I did not rerun the whole fast set.
  The single test fails in the way the auditor describes.
- **54 (gap).** The kit's own CI workflow runs a script that was removed. Reproduction exits 1. ci.yml runs
  scripts/sfk/ci_base.py in 7 steps. The file is gone, and changes/x2-ci-base-and-templates-removed.md says it was
  removed. A hand-started job would stop at that step. I did not check the FACTORY_TEST_DATABASE_URL claim.

## Builder 5 (settings, owner commands, words)

- **14 (gap).** The page issue does not carry the approve-local command in practice mode. Reproduced, and I also
  checked the factory page and status stdout. FIRST_HOUR step 9 says the page prints the approve-local command
  beside each waiting item. The issue body has only 'approved on <12 chars>; owner_approval: ...'. The command
  exists only in page.json's sentence (page.py:322). The owner is left without the command or the full 40-character
  version.
- **17 (gap).** A hand-edited setting that doctor passes crashes plan check and queue with a traceback. Reproduced.
  wave_size "12" gets no doctor problem, but plan check and queue die with TypeError. owner_items_max "x" is flagged
  by doctor, yet machine --once still dies with TypeError. Settings are a hand-editable JSON file and the kit names
  bad owners and mode in one line elsewhere.
- **18 (gap).** approve-local with a mistyped version says written and nothing says it was ignored. Reproduced. The
  command exits 0 with 'written: ...' for a wrong version. The PR does not merge and the page still says it waits,
  with no mention of a refused record. This is the main way a practice owner approves, and typing or copying the
  version wrong is plausible.
- **22 (gap).** A mistyped release setting is accepted, then crashes the pass after prod was pushed. Reproduced
  (exit 1). rule_problems validates no numeric release settings, so rollback_minutes as a string such as "30" is
  accepted. At the first failing production verify, promote has already pushed prod and then evaluates `<=
  cfg.get('rollback_minutes')`, which raises TypeError. machine_once catches only FactoryError and OSError, so the
  pass dies before the page refresh. prod is moved with no status. A quoted number is a realistic typo.
- **35 (gap).** The secret finding item says 'press the button', but there is no button, no printed command, and
  approve-local is refused. Partly refuted. The 'can never be cleared' claim comes from a set-up the wizard never
  produces: wizard.py:632-634 always sets approval_source records and a default approval_store. With those set,
  approve-local --value handled succeeds (I ran it, exit 0). What stands is narrower. The finding item's sentence
  says 'press the button' but, unlike plan and card items, does not use press_sentence. With no approve_url the HTML
  says 'Nothing here can be pressed' and neither page nor issue prints the command. I saved a corrected repro that
  exits 1 while no command is printed.
- **38 (gap).** A misspelt `lander` value is not validated and the factory lands the project's change. Reproduced
  (exit 1). With adoption '' and lander 'Old', machine_once merges the project's change and config_problems says
  nothing. mergejob.py:1577 tests only lander == 'old', so any other value acts as factory and fails open. SETTINGS
  documents 'old'|'factory', and other enumerations such as approval_source are validated. The settings change is
  made by pull request and the owner can mistype it. The adoption typos stayed safe only because lander was old, so
  the real fault is the unvalidated lander.
- **40 (gap).** A mistyped lander ('Old') is accepted and lets protect --apply replace the old protection at step 0.
  Reran it. Settings validation raises no problem for lander 'Old', and protect only checks == 'old', so it applies
  the factory protection with zero steps done. That locks out the old process. Every other setting in common.py is
  type-checked, so this omission is real and the consequence is severe.
- **50 (gap).** Garbled numbers and lists in settings pass the check then break the card. Reproduced. max_failures
  'three' and max_review_rounds 'x' pass config_problems, then every tick leaves the card waiting with a TypeError
  that names no setting. parallel 'two' makes runner.tick raise ValueError. risk_labels as a string silently drops
  the card's risk label. Needs a hand-edited file, but a real owner edits it.
- **55 (gap).** On a project with no page buttons the page prints ONE command to 'copy as it is', and for a parked
  card it is `--value drop`. press_sentence in page.py always prints values[0]. For a parked card that is 'drop',
  while drop, simpler and more are all offered. FIRST_HOUR line 163 says to copy the printed command as it is. The
  repro through the page code exits 1.
- **56 (gap).** `release-card` answers a parked card on a project that HAS a page and records. PRD line 135 and
  README line 86 say release-card works only when there is no page. The factory.py release-card branch only calls
  runner.release, with no page check. The repro, which runs the real main(), exits 1 with '#1 dropped'.
- **57 (gap).** `lessons_max_lines` is ignored when agents read the lessons. agents.py has a fixed LESSONS_MAX_LINES
  = 100 and never reads the setting. The merge job and learn.py do use cfg['lessons_max_lines']. The repro exits 1:
  with 300 set, a 250-line file is cut at 100 in the builder prompt. The wizard offers the setting to the owner.
- **58 (gap).** `runner_interval_seconds` and `factory run --interval` are two names for one thing, so the page
  calls a healthy runner dead. factory.py passes interval=a.interval or 300 to runner.loop and never reads
  runner_interval_seconds. heartbeat.intervals uses 2 * runner_interval_seconds. common.py describes the setting as
  'the wait between passes'. A runner started with --interval 900 is shown stale after 11 minutes. The repro exits
  1. The default case is unaffected.
- **59 (gap).** wave size and task size limits from the settings are held by no test (mutation survives). The
  mutation repro exits 1: with the settings lookups replaced by constants, the listed tests still pass. The PRD says
  each limit is held by code and a test. The behaviour is correct today. Only the test hold is missing.
- **60 (gap).** `doctor` accepts nonsense limits in silence (wave_size 0, max_failures 0, parallel "two"). The repro
  exits 1: doctor names none of the bad limits, while plan check then refuses every plan with 'more than the wave
  size 0'. A hand-edited settings file is a real set-up. SETTINGS.md says doctor checks the settings in use.
- **65 (nit).** Wrongly typed settings give a traceback instead of a one-line refusal, and doctor does not flag
  them. Reproduced: 'parallel':'many' makes `status` raise ValueError, 'test_cmd':5 makes `adopt` raise TypeError,
  and doctor is silent. Requires a hand-edited or PR-edited settings file, and it is a robustness defect rather than
  wrong behaviour on normal paths, so nit.
- **74 (nit).** `factory doctor` dies with a Python traceback on a hand-edited `models.primary`. Reproduction exits
  1 with AttributeError: 'str' object has no attribute 'get' in flow.family via two_families. A hand-edited settings
  file is a real set-up and doctor is the tool meant to explain it.

## Builder 6 (adoption, marks, records)

- **5 (blocker).** A builder or reviewer account can forge the cut-over mark; `protect --apply` then runs while the
  old queue still lands. Reproduced (exit 1). cutover.readers() returns adopt.accounts(), which includes builder,
  reviewer and reviewer2. Six forged steps from bot-build, bot-review or bot-review2 are believed, and `protect
  --apply` is applied; the same mark from old-agent or a person is ignored. A second run shows one forged step
  freezing the hand-over and putting 'cut-over is at step 2 of 8' on the page. This goes against the kit's own
  heartbeat rule, where a mark is read only from the login that writes it. THREAT_MODEL lists a steered builder or
  reviewer as an attacker, and the hook blocks only comment edits, not new comments. Reached through the real page-
  issue comment path and the real `protect` command. The `protect` bypass needs a person to run it, so the main harm
  is the frozen queue plus a false page.
- **6 (blocker).** A builder or reviewer account can pre-post the findings mark and hide a later secret finding.
  Reproduced (exit 1). adopt._readers() is the same all-factory-accounts set, and marks.find() takes the first
  matching comment. A bot-build mark with handled ['pr1'] makes the later real secret in change #1 produce no page
  item and no owner item. The key 'pr<number>' is easy to predict. The machine really did post 'would have failed:
  privacy scan' on the change, so the finding is real and hidden only by the forged mark. Same root cause as the
  cut-over mark finding.
- **7 (blocker).** The old queue label stays on a change after a new push or a dismissed approval; the old queue
  merges the ungraded head. Reproduced (exit 1). Grep shows no remove_label call for old_queue_label anywhere (only
  runner.py removes other labels). After the label is added at the approved head and the builder pushes a head with
  src/evil.py outside the task paths, the machine marks the new head factory/grader failure but leaves the label.
  The old queue then merges the ungraded head and src/evil.py lands on main; it is flagged only afterwards. It needs
  the opt-in old_queue_handover, which is a real configuration. The kit's merge rule is one exact approved version,
  so handing over by a label that survives a new head breaks it.
- **8 (blocker).** After all eight cut-over steps the factory still lands nothing: adoption stays 'observe' forever.
  Reran it. QUICKSTART and PRD say the cut-over ends observe mode, but wizard.py writes adoption: observe and no
  step, card or page line changes it. After 8 of 8 the machine says '#1 not run: observed: would have passed' and
  nothing lands.
- **15 (gap).** A landed plan leaves a false 'unverified, labelled done but not on main' roadblock. Reproduced
  through the normal path. The plan PR merges, card #4 closes as stage/done, and main shows 'Plan change (#5)'. The
  page still says 'Card #4 is held at unverified: labelled done but not on main', and the same text appears as a
  roadblock. The landing's task id is 4.p and the page looks for 4.
- **31 (gap).** adopt copies a secret from an old commit message into the as-is record it puts on main. Reproduced:
  the ghp_ token from a commit subject is written verbatim into as-is.json (local and in the settings PR) and
  `factory scan` on the file exits 1. adopt.history lists subjects with no redaction, although leaks.redact exists
  and the kit's own scan gates every factory change (the settings PR would carry a hit). The secret is already in
  git history, so exposure is not new, but the kit creates a new file that its own scan rejects and says nothing.
  Real entry: `adopt`.
- **33 (gap).** Cut-over completes (all 8 steps) but adoption: observe stays on, so the factory never lands and the
  page still says the old process decides. Reproduced (exit 1). Step 8 checks only `lander`. Nothing in the steps or
  in leftovers() mentions `adoption`, and docs/QUICKSTART says the cut-over ends observe mode. After step 8 with
  adoption: observe still on main, an approved change gets 'observed: would have passed' and nothing merges, while
  the page says 'The old process still decides'. The kit's own end-to-end walk (tests/walk_old.py:598) sets adoption
  to enforce together with lander, so the intended end state exists but is neither checked nor told to the owner. It
  is a stall with no pointer rather than a wrong landing, so I rate it a gap, not a blocker.
- **34 (gap).** Setting up the old queue: the cut-over compares the workflow file name with the run's display name.
  The original repro gave a false pass in my copy only because the project folder was missing (default was ''); I
  copied the project and it then exits 1. The wizard prompt asks for the workflow FILE name, and find_old_queue
  returns wf.name ('old-queue.yml'). cutover.finished() compares that with run['name']. gh.workflow_runs returns
  GitHub's raw workflow_runs, where `name` is the display name ('Old queue') and the file is in `path`. So a run in
  progress does not stop step 2. leftovers() also matches only a 'name: <value>' line. The existing tests use only
  display-name values. A standalone repro that does not need the project folder is saved.
- **36 (gap).** Hand-over switched on with old_queue_label empty: the approved change waits silently. Reproduced
  (exit 1). With old_queue_handover true and no label, the machine posts no factory/merge status and the page's
  first items are empty. With handover off it posts 'ready; lands after the cut-over' and the page counts the
  change. Nothing in config_problems rejects handover without a label. It is a hand-edited setting, and the only
  word to the owner is the machine's pass line. A minor gap.
- **37 (gap).** Builder-posted factory/observe status rewrites the page's observation line. Reproduced (exit 1).
  adopt.observations() and _found_now() read factory/observe from every factory account, builder included.
  flow.checks_state's own docstring says anyone with write access can post a status under any name, and the kit
  reads other statuses only from the runner or machine. A builder's newer 'would have passed' replaces the page line
  while the machine's own status says it would have failed. The machine does not post again, because it reads only
  its own statuses. Same root cause as the forged marks. Here the secret still appears through the earlier mark.
- **66 (nit).** One failed GitHub call while adopt opens its settings PR wedges every later adopt until the branch
  is deleted by hand, and the message names the wrong command. Reproduced (three retries all exit 1).
  open_settings_pr creates the branch before writing files and refuses any existing branch with no open PR; its
  message says 'run set-up again' even when called from adopt. The refusal is explicit about what to delete, so the
  owner is not silently stuck; wedge plus wrong command name is a small defect.
- **67 (nit).** adopt never settles: every merge of the as-is record demands another settings PR. Reproduced: three
  adopt runs, each after merging the previous record, opened PRs #3, #4, #5. The record contains main's own sha and
  lists the previous 'Set up the software factory' commit, so merging it always changes the next record; adopt has
  an 'unchanged' branch whose intent is idempotence, which this defeats. Only happens when the owner re-runs adopt
  and each PR is optional, so low impact.
- **68 (nit).** adopt records a stale main when its fetch fails, exits 0 and warns nothing. Confirmed in code
  (adopt.as_is fetch uses check=False while page.py fetches with check) and by the repro (recorded sha differs from
  real main, exit 0, page refuses). The repro's world stubs GitHub so API calls still succeed; in a fully offline
  case adopt's GitHub reads would fail anyway, so it matters mainly when git transport fails but the API works.
  Hence nit.
- **71 (nit).** plan_rounds_notice is a setting, a constant and the word six in three messages. Reproduced. With
  plan_rounds_notice 2 the owner-facing text still says six checked rounds, while flow.py:1521 prints the real
  number. A wrong number in owner text, but the setting is undocumented and the default is six.

## What the round could not show without a real run

The agents listed these as things only real GitHub, the real tools or a cloud account can show. Builder 3 folds
them into the last section of the README, each with what the first real run must check; duplicates are merged.

- (new-setup) Real GitHub: whether CODEOWNERS owners written as the approval-page name (for example @owner or an
  email) plus require_code_owner_reviews=true makes any pull request touching .github/ or .factory/ (lessons,
  settings changes) impossible to merge, because the owner approves with a record and not a GitHub review. Check:
  open a lessons pull request after protect --apply and see whether GitHub refuses the merge by the merge account.
- (new-setup) Real tools: doctor's sign-in test counts any exit code 0 from the model tool as signed in without
  reading the answer. Check with a tool that is signed out whether it exits non-zero and doctor then reports
  PROBLEM.
- (new-setup) Real container: real mode with a working Docker or Podman was not shown (no daemon here). The first
  real run must check that set-up, doctor and run agree on the sandbox, and that setup_real_without_sandbox.py is
  fixed by an actual question about the container.
- (new-setup) Real GitHub: the README-only plan deadlock and the duplicate page issue are shown with the in-memory
  GitHub, but the first real run should confirm whether branch protection really blocks the owner from fixing
  README.md outside a factory pull request.
- (new-setup) Real GitHub: the health roadblocks open_prs_over_2_days and prs_over_400_lines appeared on the first
  plan pull request here because the in-memory pull request carries no created_at, additions or deletions. Check
  that a real fresh plan pull request does not raise them.
- (new-setup) Real GitHub: concurrency of two queue passes (the owner's `factory queue` with the runner loop) was
  shown only with threads on the in-memory GitHub. A real run should check the same with two terminals.
- (new-setup) Real tools: whether the planning model really reads the installed skills from the project's .claude/
  or .codex/ folder (needed for the plan chat), given that install_then_plan.py shows those folders block `plan
  open`. The plan chat itself (the model asking questions in rounds) cannot be run without a real model.
- (new-build) Whether GitHub accepts a builder-token `gh issue edit --remove-label` / `gh api graphql`
  mergePullRequest mutation on the real repository. The pre-tool hook allows both in practice mode (guard_cases.py).
  Real mode's relay should refuse them, and branch protection should refuse the merge. The first real run must try
  both as the builder account.
- (new-build) Whether the builder token's GitHub permissions (issues: read and write) let an agent change labels on
  a card. FIRST_HOUR says to grant that permission, and the kit never checks who removed a risk label.
- (new-build) The real model tools' wording when they hit a usage limit, a lost sign-in or a lost network. Waits are
  matched by regex on the last lines of the agent output, so the first real run must compare real output against
  `wait_patterns`. The rate-limit misread in f_ratelimit_task_wait.py shows how a task about the product's own topic
  can collide.
- (new-build) Whether gitleaks is installed on the machine that lands work, and whether GitHub push protection is
  on. Without gitleaks the built-in scan misses SendGrid, Twilio and Mailgun keys (scan_cases.py). A leaked key
  stays in branch history either way.
- (new-build) GitHub's real answer to a lost merge reply. The fake flips PR state atomically, so a half-done landing
  could not be shown.
- (new-build) Real mode's container (no sign-in, no approval folder), the cloud approval function with its signing
  key, the staging and production commands, and the real update-branch behaviour on conflicts. None can be exercised
  with the in-memory GitHub.
- (new-build) Whether a symlink committed by an agent is dereferenced by the real grading wrapper
  (FACTORY_GRADE_WRAPPER) and what the container can see. In the plain wrapper used here it resolved to
  /etc/hostname.
- (new-owner) Real ECS/hosting deploys: whether staging_cmd, production_cmd, rollback_cmd and running_cmd are
  idempotent and whether running_cmd can read the live version straight after a deploy. A lagging read-back is
  exactly the transient failure that triggers the staging pause deadlock (f1).
- (new-owner) Real secret_cmd against a real store (vault, aws ssm): that release_env hands each step only its own
  environment's secrets was shown with a stand-in, but not that the real store's errors or stderr never reach the
  page.
- (new-owner) HOME is passed to every release command (clean_env allowlist). Whether the machine's real HOME holds
  sign-ins (aws, gh, ssh) that a landed project script run by production_cmd could read. Check on the first real
  machine.
- (new-owner) The machine's real clock, NTP and boot behaviour: the heartbeat clock-skew case (f12) and the
  machine's own wake timer (cloud/machine.json), neither of which can be driven without a cloud account.
- (new-owner) Whether branch protection really lets an owner who is not the merge account fix garbled settings on
  main by hand (f11), and which GitHub admin-merge path the owner would use.
- (new-owner) The runner and machine as two real processes on one computer: the page issue written by both (runner
  after_pass and machine_once), and whether the first-hour set-up shows one stable body or two writers flip-
  flopping.
- (new-owner) Lessons approval and landing: the lessons proposal opened a card and pull request (task/500.l) but the
  card stayed in intake in this harness, because the scripted agents and the runner were not driven. Run one real
  lessons card to approval.
- (new-owner) Real approve_url, approval function and signing. Records here were signed with a local openssl key and
  written straight into the store, which skips the function and the cloud sync.
- (new-owner) rollback_minutes against a real slow deploy. FACTORY_NOW is frozen inside a pass, so a release that
  really takes longer than the window was not shown.
- (half-adopt) The settings pull request must go through the project's real branch protection. In the simulation I
  landed it with a stand-in old queue. In the real project the required `docs-check` is already red on main, so the
  settings pull request cannot satisfy protection without an admin override. The first real run must check whether
  the old queue can land it at all.
- (half-adopt) The old CI will run on the files the settings pull request adds (docs/plan/*.md, docs/program/PRD.md,
  wave-1.json with TBD markers, .factory/*). Set-up's before/after guard only runs commands listed in
  project_checks. A real linter, markdown check, or a 'no TBD in repo' rule in CI that is not in that list could
  turn red on the settings pull request. Check this on the first real run.
- (half-adopt) install writes the 18 flow skills into the user-wide folders the user-wide skills folder and the
  user-wide skills folder. It never touches the project tree on an adopted project. That is designed and documented,
  but it affects every project on the computer. I ran an early install before pointing HOME at my work folder, so 18
  factory-flow-* folders were written to the user-wide skills folder and the user-wide skills folder, outside my
  work folder. A cleanup command was denied. Whoever owns this machine should delete them.
- (half-adopt) Real GitHub behaviour of the settings-branch writes (branch created, then files) under real network
  failure, rate limits and 422 responses. The stand-in only fails on command. Interruptions in r02 and r10 are
  simulated.
- (half-adopt) Real branch protection with the matrix check names ('test (3.10)', 'test (3.11)'). adopt never reads
  or records the old protection or its required checks, and protect is refused while lander is old. Whether the
  later protect and cutover keep or replace those names can only be checked against real GitHub.
- (half-adopt) Real secret scanning of a pull request from an old agent (feature/deploy-script holds a ghp_ token).
  The machine pass skips every pull request the factory did not create, so the kit's scan never looks at it.
  Offline, `factory scan-diff` finds it only when run by hand.
- (half-adopt) Real model tools: doctor's 'signed in' check and install's hook were run against stand-in `claude`
  and `codex` scripts that print ok.
- (half-adopt) Real flakiness rate. adopt runs the gate only twice. A test that fails 1 time in 10 would pass both
  runs and not be flagged as unstable. Only many real runs show the true rate.
- (half-adopt) Concurrent runs (two set-ups, or set-up and adopt at once, in the same working copy or against the
  same GitHub). Not exercised: the in-memory GitHub is single-process.
- (half-observe) GitHub workflow_run JSON: confirm whether `name` is the workflow display name or the file name,
  because cutover step 2 and the leftover check depend on it (old_queue_workflow_name_vs_file.py).
- (half-observe) Whether the real merger account may edit a comment another account posted. The fake lets any
  account edit, so the forged findings mark behaves differently on real GitHub (the page write may fail instead of
  the finding being hidden).
- (half-observe) Whether a real agent token can post commit statuses (builder_status_rewrites_observation.py assumes
  it can).
- (half-observe) Whether the real old queue merges the current head of a labelled pull request when its label event
  fires (handover_label_survives_new_push.py assumes it does).
- (half-observe) Real GitHub 404 on gh.pr(N) for a forged findings mark with a bad pr number. The fake raises
  StopIteration, so this was not counted as a finding.
- (half-observe) The flaky test: whether the gate's two runs on main report `unstable` in practice. The test is
  random, so it cannot be shown deterministically offline.
- (half-observe) gitleaks versus the built-in secret patterns. Only the built-in scanner was available offline.
- (half-cutover) Whether an old-queue workflow run triggered by a label on a pull request reports the PR head commit
  as head_sha (the kit asks only for runs on main's head, so step 2 would be vacuous): read one real run's JSON.
- (half-cutover) Whether GitHub's label lookup and the workflow expression contains() ignore case, as step 1 assumes
  the opposite: label a real PR 'Ready-To-Merge' and see whether the old queue fires.
- (half-cutover) Whether a human admin, with enforce_admins on and merging restricted to the merge account, is
  really unable to merge a settings pull request or a leftover person's pull request after step 7 (the fake models
  GitHub's restriction; real GitHub may offer a bypass).
- (half-cutover) Whether the builder/reviewer agent tokens can post comments on the page issue (they can in the
  fake): if so, the cut-over record can be forged by an agent before the runner writes it.
- (half-cutover) Branch protection that lives in a GitHub ruleset rather than classic protection: gh.protection
  returns 404/None and step 6 would pass while required checks remain. Read both API shapes on the real repo, and
  the real 'checks' (app_id) versus 'contexts' lists for matrix jobs.
- (half-cutover) Whether the account a real old agent uses has login 'name[bot]' (GitHub App) or a plain name;
  old_agent_accounts must hold the exact login or step 3 passes with that agent's PR open.
- (half-cutover) Whether protect's direct CODEOWNERS write to main is accepted while any old protection remains
  between steps 6 and 7.
- (half-cutover) The production promote record (signed approval, approval_store path, approve_url) and the rollback
  path of a real release: only staging was exercised.
- (half-cutover) The scheduled nightly workflow and the old queue workflow running on real Actions after the cut-
  over, and which account the old queue merges as.
- (half-cutover) Real model tools for the retire card's builder, and whether the owner's .github and .factory
  ownership rules let any agent change those files.
- (tree-names) Baseline: tests/fast.py gives 1613 of 1614 passing; the one failure,
  test_services.test_set_up_prints_the_one_command_to_store_a_secret_and_never_asks_for_it, fails because set-up
  cannot get the runner's login without a signed-in gh. That is this sandbox, not the kit. The first real run must
  confirm the same test passes where gh is signed in.
- (tree-names) Whether a real Claude Code or Codex PreToolUse hook sends FACTORY_TASK_PATHS and FACTORY_ACCEPT_PATHS
  exactly as agents.safety_env writes them. glob_dot_slash.py and comma_in_task_path.py show the hook reads those
  two variables differently from the merge job, but the hook was driven through hook.main with a hand-built
  environment, not by a real tool.
- (tree-names) Whether the runner's page (written with the local settings) and the machine's page (written with
  main's settings) ever both run against the same page issue. page_two_configs.py proves the two passes pass
  different settings to page.post. Which one a real project sees depends on checks_on and the timer.
- (tree-names) The adapters.Adapter.alive removal could not be shown by the fast set, because the conformance test
  that calls it is a slow test. dead_code.py proves no caller in scripts/ by search. The full run (python3 -m
  unittest discover -s tests -p 'test_*.py') should be run once with it removed.
- (tree-names) Whether gitleaks, when installed, honours secret_scanner on the checks machine. The simulation had no
  gitleaks binary, so only the refusal path and the silently accepted typo were shown.
- (tree-process) Python 3.9 itself is not installed here (3.11 to 3.13 only). The kit's code parses under the 3.9
  grammar and uses no 3.10+ library call I could find, but README's 'Python 3.9 or newer' needs one real run on 3.9.
- (tree-process) GitHub's behaviour with the CODEOWNERS file and 'require code owner reviews' that `protect --apply`
  writes for an owner NAME (finding protect_names_a_stranger_as_codeowner): the first real run must check whether a
  change under .factory/ (settings, lessons) can still land when the owner name is not a GitHub login with write
  access.
- (tree-process) gitleaks is not installed here, so the page's secret scrubbing ran on the built-in patterns only.
  14 of 16 planted secret shapes in a card title were withheld. An opaque 'Authorization: Bearer <32 hex>' text and
  a token split by a space were shown. The first real run must check what gitleaks adds.
- (tree-process) `gh api user` (set-up's default for the runner login) and every call that needs a signed-in gh or
  the three tokens: set-up, protect, doctor and cutover were only run against the in-memory GitHub.
- (tree-process) The cloud template, the approval function and a real machine wake timer: whether
  `machine_wake_minutes` (default 60, used by the page's 'machine has gone quiet' note) matches a changed
  `WakeSchedule` parameter cannot be shown without an account.
- (tree-process) A real `codex exec -` / `claude -p` run: whether the skills installed by `install` are read by the
  tools, and whether the Claude Code pre-tool hook runs (docs/CODEX.md and adapters.py disagree about it, see the
  finding).
