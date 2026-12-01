# Wave 20: what the third landing left open

This is a plan, as of 26 November 2026, for wave 20 of Kilburn's own build; status: built in the fourth landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Landing 3 put waves 18 and 19 on main. This file holds what was found on that commit afterwards: by the
independent auditor's check of the landing, by reviewers' last notes, and by go-ahead round 2, whose findings are
added below when it reports. Every task needs a test through the real path that fails when the fix is removed, and
a pass from a reviewer who is not its builder.

## Found by the auditor's check of the landing

- **W20-5. A missing test tool is said as missing (builder 7).** Two tests failed on a Python 3.9 that had no
  pytest. The first explanation written here (the kit misreading that Python's test output) was wrong, and the
  builder and the auditor each showed it: with pytest present both tests pass with no change to the kit. What was
  wrong in the kit: a judging command whose tool is not installed was reported as "ran no test" where it should
  say the tool did not run and why. That holds on both paths that read a runner's output (the build's grade and
  the spec's judging command), each with a test through the merge job.
- **W20-13. No test depends on what is installed (builder 7).** The same two tests passed or failed by whether
  pytest happened to be installed for the computer's own Python. Every test process gets a stand-in for the runners
  the fixtures call, found before any installed copy, in every form a command can name it; a test that reaches an
  installed runner fails a guard. The signing tests use the real openssl and are skipped, said in capitals in the
  run's last line, where it is absent.
- **W20-6. The commands page's test on Python 3.9 (builder 8).** The test read a flag of the standard argument
  parser that differs between Python versions. It decides from what the real parser accepts.
- **W20-7. The oldest supported Python is run, not promised (builder 6).** `tests/fast.py --python` runs the quick
  set under a named Python, with that Python first on the path for every child process; `tests/push.py` runs it on
  the oldest supported one too; a frozen commit is run that way before it lands.
- **W20-8. The follow-ups of wave 18 are written down (builder 2).** W18-57 to W18-76 existed only in commit
  messages. They are listed in BUILD-W18.md with the test that holds each.
- **W20-9. A size check that did not run says so (builder 2).** Without main to compare with, the ceilings test
  passed. It says it did not check, as the change-note line does.
- **W20-10. One line of W18-59e is not held (builder 5).** Putting the old "begun" rule back leaves its tests green.
- **W20-11. Build notes in published files (builder 9).** The reader's interface and README, the real-run list,
  the design page and one settings row still name waves or the build's own tests.
- **W20-12. Nothing guards the absence of commands in the slice (builder 12).**

## From reviewers' last notes

- **W20-1. The page after a landing (builder 3).** The code paragraph showed "not mapped yet" from each landing
  until something mapped the new head. It shows the newest kept map and says how old it is.
- **W20-2. Warnings (builder 6).** The full set printed two Python warnings, one of which a later Python makes an
  error. Fixed at the cause; a warning from the kit's own code fails both sets.
- **W20-3. Second guards (builder 10).** Two fixes of wave 18 each had two guards and a proof for one.
- **W20-4. One way to the safe text (builder 7).** One import path; the last posting site goes through it.

## From go-ahead round 2

Round 2 ran on the third landing: eight hunters (three on a new project, three on a half-built one, two on a very
large one), two reviewers of the whole tree, and a second agent for each report who tried to refute every finding.
491 cases were tried and 359 worked. 121 findings were reported; 73 were confirmed: 10 blockers, 45 gaps, 18 small.
The round is not clean. Each finding below is a task: a test through the real entry that fails without the fix, and
a pass from a reviewer who is not its builder. The words after each title are the second agent's, shortened.

### For builder 17: releases and the page

- **R2-10 (blocker). A failed staging pauses landings 'until a later version verifies', but the fix cannot land while
  paused.** Re-ran f_staging_deadlock.py in my own copy and it exits 1. mergejob.machine_once sets stop = held when
  release.paused() is true, so neither pass_once nor the red-main fixer path runs. The only item offered is staging
  'retry' (release.staging_item, values ['retry']), which re-runs the same broken version. The docs (HOW-IT-WORKS,
  FAULTS 10, PRD) all say landings pause until a later version verifies, and the page says …
- **R2-11 (gap). Staging and production steps are silently skipped when FACTORY_GRADE_WRAPPER is not set (practice
  project).** Re-ran f_practice_no_staging.py and it exits 1. mergejob.py:2157 stops landing for a missing wrapper
  only in real mode ('a practice project grades as you'), and landing does happen in practice. The release call at
  line 2212 is gated on cfg['_wrapper'] being truthy with no mode check. release.py never uses the wrapper. Staging
  therefore never runs in a practice project that sets staging_cmd, and no status, item or …
- **R2-12 (gap). Production push refused (protected `prod` branch): page says 'releasing' for ever with no reason, and
  statuses pile up.** Re-ran f_prod_push_refused.py and it exits 1. release.promote posts the pending 'releasing'
  status before the push. A refused push raises Refused, so the record is never marked applied and every pass retries.
  stopped_mid_release posts a failure status and promote then posts a new pending one, so the page always ends on
  'releasing' with no reason. The refusal text goes only to the machine's out(). I measured 2 to 9 …
- **R2-13 (nit). Page names cards that were not part of the failed release (staging pause and production rollback).**
  Re-ran f_rolledback_names.py and it exits 1. release.named() with no old version lists the cards of the latest
  landings, so a failure of T12 alone is shown as 'cards T12, T11'. The production line says T11 'rolled back'
  although T11 was fine in production. It happens on any failed staging after more than one landing. It is cosmetic
  but misleading about which card to fix. The docstring says 'latest landings', so it …
- **R2-14 (nit). A failed release with no rollback_cmd says 'There is nothing earlier to go back to' although
  production was at an earlier version.** Re-ran f_norollback.py and it exits 1. release.offers computes can_go_back =
  bool(was) and bool(rollback_cmd), and the sentence blames the missing earlier version in both cases. With an earlier
  version present and rollback_cmd empty, the real cause is the missing setting and it is not named. The choices
  ['retry','hold'] are still workable, so the harm is wording only.
- **R2-61 (gap). Practice-mode project with staging_cmd never stages or releases.** The repro ran and exited 1 through
  machine_once. mergejob.py:2212 gates release.pass_once on cfg['_wrapper'] with no mode test. The grading refusals at
  :1669 and :2157 apply only in real mode, and docs/FIRST_HOUR.md says a practice repository needs no container.
  release.py never uses the wrapper. SETTINGS.md says staging_cmd 'Runs after a landing' with no wrapper condition. A
  practice project with staging_cmd and no …
- **R2-22 (gap). Page says 'Nothing has landed through the factory yet ... it changes when the first card lands' after
  a factory change has landed.** page.adopt_findings reads only the 'landed' list frozen in .factory/as-is.json on
  main. FORMATS.md says that file is written by adopt, and adopt.landed (live) counts the landing. The page's own
  sentence says it changes when the first card lands. After the first landing, the ordinary case right after adoption,
  the line stays until adopt is re-run and a settings PR is merged. It exits 1 in my copy.
- **R2-24 (gap). On a busy day the 3000-character page cut drops an owner item and the whole Roadblocks section
  although the code says they are never cut.** page.py says the owner's items, the first items and the roadblocks
  'come first and are never cut'. Yet the hard cut at POST_LIMIT runs when the first block alone is too long. I reran
  it with the default owner_items_max (5), so it needs no unusual setting. Twelve observed changes with three secrets
  and three approved ones give 3 owner items, below the limit. One secret finding for change #112 and the whole ## …
- **R2-34 (gap). Page says main fails while the machine says main passes.** Ran it: the machine posts 'main passes'
  while the page still opens with 'tests fail on main... Fix main first'. adopt.gate_notes reads only the committed
  as-is record and never the newer main status. Here the trigger is the shell-command fault above, but the page also
  goes stale whenever main is fixed after adopt. The docs do tell the owner to rerun adopt, so I rate it a gap, not a
  blocker.
- **R2-63 (gap). Page shows a different evidence class for the same statuses depending on who writes the page.** The
  repro ran and exited 1. page.checks_class counts only {the login writing the page, accounts.merger} and leaves out
  accounts.runner. In the default checks_on: runner mode the runner posts factory/scan and factory/test. The page is
  normally written by the machine loop (FIRST_HOUR.md), and the merger account is needed for a staging_cmd
  (SETTINGS.md:227). With a merger login that differs from the runner's, the page …
- **R2-65 (nit). Page 'attempts N/M' leaves out the other family's one extra run that flow counts.** The repro ran and
  exited 1. flow.out_of_attempts adds max_failures + more + 1 when other_spec or other_build is set. The page computes
  only max_failures + spec_more or more, so it prints 3/3 while the next pass still allows a run (out_of_attempts
  returns ''). It is a display-only mismatch.
- **R2-3 (gap). The page says 'as that line says' for a refused plan but never prints the line.** Reproduced. The page
  text points at 'that line', but the reason (the open question at requirement.md line 12) is shown only in the
  factory/grader status on the pull request. The owner reading the page cannot tell why the plan was refused.
- **R2-8 (gap). Page offers drop/simpler/more before the runner has parked the card, so the owner's first press is
  silently void.** Reproduced (exit 1). page.offer() builds the parked choice from this pass's decision
  (d.get('parked')), but the version hash is made from the card's pre-park state. The next runner pass parks the card
  and changes the state fields, so the press on the old version no longer matches. The press gets no refusal comment,
  the card is not dropped, and the page then offers a new version. It is not data loss, since pressing …
- **R2-9 (gap). Main-red repair opens a second urgent card, which stays on the page after main is green.** Reproduced
  (exit 1). selfreport.main_red keys its card on main_sha[:12]. mergejob opens one when the status on that sha says
  'attempt 2'. Card 500's own spec landing creates a new main sha that is still red, so the next two tests of it open
  card 501 with paths limited to card 500's spec files. Any urgent card therefore hits this, because its spec always
  lands on main first. After card 500's fix makes main green, …
- **R2-26 (gap). Approved change blocked by loosened main protection shown as waiting for approval.** Reran b03: exit
  1. The page still lists the card under 'waiting for your approval' and says nothing about protection being
  incomplete. Restoring protection lets the same approval land the change, so it was approved all along. The only
  message is a status on the PR. A real path (the machine pass and the page) and a real set-up (someone edits branch
  protection).
- **R2-70 (nit). PRD says release-card works when no approval address is set; set-up always makes a page issue, so the
  command is always refused.** Reran. With page_address empty and page_issue set, release-card exits 1. PRD line
  158-160 equates 'without a page' with 'no approval address set'. The code (factory.py:340) tests the page issue.
  COMMANDS.md says 'only on a project with no page', which is consistent with the code. The refusal message points the
  owner at the page buttons, so this is a parenthetical in the PRD and RUNNER.md that misleads, not a dead …

### For builder 18: set-up, adoption and the scan at size

- **R2-16 (blocker). An interrupted set-up leaves its files in the project and the later git pull is refused.**
  Reproduced (exit 1). wizard.py undoes only on FactoryError; install.py undoes on BaseException. QUICKSTART,
  FIRST_HOUR and HOW-IT-WORKS all say a stopped set-up leaves no file behind. Ctrl-C is a real entry, and the later
  pull fails on .factory/config.json.
- **R2-5 (gap). An interrupted set-up leaves the settings files, and the rerun says the working copy is as it was.**
  Reproduced with a KeyboardInterrupt in the gate proof, then a rerun. The rerun prints 'Your working copy is as it
  was', but git status still lists the files. The rerun's journal treats the first run's leftovers as pre-existing, so
  its undo leaves them. After the settings pull request is merged, git pull is refused on untracked
  .factory/config.json. A Ctrl-C during the slow gate proof is a realistic path.
- **R2-45 (nit). An interrupted set-up leaves its files behind.** Ran it: a KeyboardInterrupt in the gate proof leaves
  .factory/, .gitignore, docs/plan/ and docs/program/ untracked, and a later plan check runs against the blank
  templates. COMMANDS.md:170 promises that only a refused set-up leaves nothing behind, and the wizard's undo runs
  only on refusal. Ctrl-C during a long proof is a likely event, and the leftovers are untracked and easy to remove.
- **R2-17 (gap). The settings pull request is built from the owner's working copy, so uncommitted .gitignore edits
  reach it.** Reproduced. The own-files map in wizard.py reads the working-copy text for existing files, so
  uncommitted lines are published in the PR. A real project can have a dirty .gitignore and the kit does not refuse or
  warn.
- **R2-18 (gap). adopt's requirements takes the first document in name order, so status notes beat the requirements
  document.** Reproduced. existing_requirements in adopt.py keeps the first match across sorted docs, and REQ_LINE
  matches a status sentence, so STATUS.md wins over requirements.md. The record then shows served=false for a
  requirement the requirements document marks done. A STATUS.md beside requirements.md is an ordinary layout.
- **R2-19 (gap). adopt reports a false disagreement when a requirement sentence contains a state word.** Reproduced.
  'users can mark a task as done' is reported as the state 'done' and disagrees with 'not started'. The kit's own
  served() docstring says a word inside a sentence is not a status, so the disagreement reader contradicts it.
- **R2-30 (gap). scan --history reads a whole commit's patch into memory.** Ran it: a 108 MB commit under a 600 MB cap
  ends in a MemoryError traceback. scan_history in sfk/leaks.py runs git log -p for 50 commits and holds the whole
  stdout, a split copy and joined added lines. The docs only promise a bound on commit count, not size. The cap is
  artificial and I could not check the real project. The flag is opt-in, so I rate it a gap, not a blocker.
- **R2-31 (blocker). Whole-tree scan aborts on one unreadable path and resume stops at the same file.** Ran it: a
  dangling symlink gives 'refused: cannot read zz-dangling-link' with exit 1. The earlier aws.env finding is not
  printed, and --resume refuses on the same file. scan_paths in sfk/leaks.py turns OSError into FactoryError with no
  skip. Tracked dangling symlinks are ordinary in large repos. The docs say a scan 'reports what it had' and resumes,
  and here it can never finish.
- **R2-32 (gap). adopt is silent while it works.** Ran it: all 5 output lines arrive together at the end (first line
  at 6.1 s of 6.3 s). adopt.run prints only after as_is and the gate (two runs) finish. The 175 s figure is from the
  real project and was not checked here. The behaviour is real, but the docs set no explicit silence limit.
- **R2-33 (blocker). adopt runs test_cmd without a shell, set-up and the machine use sh -c.** Ran it: a test_cmd with
  && and a pipe passes set-up, then adopt says 'tests fail on main (test: extra argument &&)'. adopt.timed calls
  release.run_at, which uses services.argv_of (shlex.split, no shell). gates._run_tests and mergejob.run_cmd use sh
  -c. SETTINGS.md allows test_cmd as text, so the verdict differs between the entries.
- **R2-35 (gap). Set-up proves the gate with installed packages linked in, adopt grades a fresh checkout.** Ran it:
  set-up passes with node_modules/.bin/mytest because gates._copy links the dependency folders in. adopt then says
  'command not found' and never mentions grade_setup_cmd or installing packages. The wizard never proposes
  grade_setup_cmd (it appears only in common, mergejob and adopt). SETTINGS.md says a fresh checkout has no
  dependencies.
- **R2-36 (nit). Set-up names the wrong command when packages are not installed (npm for a pnpm workspace).** Ran it:
  the refusal says 'the command was not found (npm test)' when the missing program is turbo. find_test_cmd returns
  'npm test' whenever a root test script exists, with no package-manager awareness. The refusal still says 'Install
  what it needs', and npm test normally works under pnpm, so the harm is a misleading label. The 'other stacks get no
  detection' claim is unverified.
- **R2-37 (gap). When tests fail at set-up the owner sees none of the output.** Ran it: a command printing "Cannot
  find module 'left-pad'" gives only the bare sentence. gates.why_red's final branch drops the captured text, which
  _run_tests keeps (4,000 chars) and adopt does show as a tail.
- **R2-38 (gap). Every page refresh and queue run checks out the whole of main.** Ran it: page --out made one full git
  worktree add of main (3.0 s of 5.2 s on 15k files). queue.plan_in_use_problems adds a full worktree to run
  plan.check_cfg. DESIGN.md:311 names sparse worktrees as the design answer for large repositories. The slowness on
  the real project was not checked here.
- **R2-39 (gap). A stopped pass leaves the whole-project checkout behind.** Ran it: after SIGTERM one factory-plan-*
  folder remained, and it was still there after a later page run. queue.py cleans up in a finally block, which SIGTERM
  skips under Python's default handler. Nothing later sweeps stale folders or worktree entries. A service stop is a
  normal event for a loop.
- **R2-40 (nit). Whole-tree scan output is unbounded and unsorted.** Ran it: 3,003 lines with the first secret on line
  3,001 and no per-kind summary. The behaviour is real, but COMMANDS.md promises only 'a hit is printed redacted', not
  a cap or ordering, so this is a usability point.
- **R2-41 (gap). Whole-tree scan is silent inside a large file.** Ran it: a 43 MB file gave 20.8 s with no output at
  ~2 MB/s. The progress line and state save in scan_paths run only between files. COMMANDS.md says it 'prints a
  progress line every few seconds'.
- **R2-42 (nit). Whole-tree scan silently skips files with a NUL in the first 4 KB, including UTF-16 text.** Ran it:
  the UTF-16 key is not found and no skip count is printed. Skipping binary files is documented, and the scan_paths
  docstring says they are left out 'and said so', but only copies and generated files are counted. The impact is
  limited to UTF-16 text.
- **R2-43 (gap). Documents comparison counts relative, glob, absolute and home paths as missing files.** Ran it: adopt
  counts 6 missing names for one document that names 5 existing files and 1 missing one. adopt.documents compares each
  backticked name containing '/' and ending in an extension straight against the repo-root tree, with no resolution
  against the document's folder, no glob handling and no skipping of absolute or ~ paths.
- **R2-44 (gap). Adopt copies document text into the as-is record, which its own scan then flags.** Ran it: a
  key-shaped backticked name is written verbatim to .factory/as-is.json, and scan-diff on that commit returns 1 hit
  with rc 1. adopt.documents appends the raw name with no scrub. Whether the real settings PR gate blocks it is not
  shown offline.
- **R2-1 (gap). A literal key typed into a command goes into the settings pull request.** Reproduced for all five
  commands. The kit's own scan catches the same key (factory scan exits 1 on it). FAULTS #9 names 'a key committed in
  a config file' as a fault the scan guards against, and plan open scans before it pushes. Set-up never scans its own
  files before pushing. Typing the key is the user's mistake, and the docs only promise to refuse a pasted value in
  the secret-NAME field. The key lands on a pull …
- **R2-6 (nit). install --force cannot replace a skill that was edited at the end, and the refusal is false.**
  Reproduced. The STAMP regex is anchored with \Z, so a line appended at the end hides the stamp. The skill is then
  reported as 'not written by the kit (left alone, with or without --force)'. INSTALL.md says an edited skill is
  replaced with --force. An edit in the middle is replaced and an edit at the end is not. Appending a line is a common
  edit, and the message is false.
- **R2-66 (gap). A skill with text appended after the kit's footer can never be replaced; doctor still says all skills
  are in place.** Reran on my copy; exits 1. install.py STAMP is anchored with \Z, so text after the footer makes
  state() return 'foreign'. _install then prints 'not written by the kit (left alone, with or without --force)' and
  exits 0. Appending a note is a common hand edit, and COMMANDS.md says --force replaces a hand-edited skill. Doctor
  does warn 'not the kit's', but it also prints 'ok ... 18 skills in place', so the claim is …

### For builder 19: the guard, secrets and the flow

- **R2-60 (blocker). Service secret reaches an agent in relay/sandbox mode although the docs say it never does.** The
  repro ran and exited 1. docs/SETTINGS.md:206 says service secret names are never passed through agent_env.
  agents.py:407 drops them with services.secret_names. relay.agent_env (relay.py:549-553) filters only with
  relay.secret_names, which does not know services, so the variable is kept. sandbox.inner_env passes the relay env
  into the container with only host-only keys removed, so the secret reaches the …
- **R2-62 (gap). Wrapper rule for real mode is enforced on the machine path only; the runner's gate path runs PR code
  without it.** The repro ran and exited 1. runner.py:538 uses gates.run_gates, which calls test_head, and that calls
  grade_head with the wrapper from the environment. In mode real with no wrapper it runs the PR's test_cmd. The
  machine path refuses the same case at mergejob.py:1669 because PR code would run as the OS user that holds the
  token. The comment at gates.py:101 says the runner's user 'already runs the builder agents', …
- **R2-67 (gap). Guard's exfil-upload rule misses a file upload whose data flag is the first curl option.** Reran
  through the real hook; 5 of 6 plain uploads are allowed. The classifier.py pattern is NET + \s[^|;&]*\s(?:-d|...).
  With the flag directly after 'curl ', only one space is available, so the second \s cannot match. Plain 'curl -d
  @file URL' is the most ordinary upload form. RT-18 passes only because its example has an extra option before the
  flag. README promises the guard stops common agent mistakes, and the …
- **R2-68 (gap). Guard refuses the REST merge and a plain push to main but allows the GraphQL merge, ref and
  protection mutations and a contents-API write to main.** Reran through the real hook; the REST merge and push to
  main are blocked, and the GraphQL mergePullRequest, updateRef, deleteBranchProtectionRule and a contents-API PUT
  with branch=main are allowed. hook.py check_gh matches only REST paths (/merge, /git/refs, /protection...). README
  says the guard stops a push to main and a merge. REAL-RUN item 9 admits only the merge mutation, as something branch
  protection should …
- **R2-23 (gap). A secret added and removed again between two passes lands in main's history and is never reported.**
  adopt.findings scans leaks.scan_diff(last, main), a three-dot net diff, for 'what landed since the last pass, by
  anyone'. Two commits that add and then remove a key between passes cancel out. git log -p shows the key, and no item
  or line is produced. The control (secret left in place) is reported. Committing a secret and quickly removing it is
  a common real sequence. It exits 1 in my copy.
- **R2-4 (gap). Container tool down in real mode is blamed on the card.** Reproduced. In real mode, runner tick checks
  only the config (sandbox.real_work_problem), not whether the daemon answers. A stopped Docker Desktop is common. The
  sorter fails to start, an attempt is charged, and the card goes to a person with 'the sorter named no kind'. Nothing
  names the container. The kit already has wait_patterns that do not charge a card for failures that are not its
  fault, and sandbox.level …
- **R2-7 (gap). An approve followed by a hold lands the change by itself once the hold lapses.** Reproduced from a
  fresh copy (exit 1). approvals.read() refuses an approve plus a later hold as 'conflicting decisions'.
  tests/test_approvals.py names that case 'a hold after an approval is still a conflict a person decides'. Once the
  hold is older than 72 h it is refused as 'ran out', the conflict disappears, and the earlier approve alone is live.
  The change lands on day 4 with no new press. SETTINGS.md says that …
- **R2-2 (gap). A task id with a space is opened as a new card on every queue pass.** Reproduced. plan check exits 0
  on 'T 9'. The card carries 'Wave task: wave-1/T 9', but queue.MARK reads it back with (\S+), so the card is never
  matched and four passes opened four cards. The cause is real and the effect (endless duplicate cards) is bad. The
  input is an unusual id, so I rate it a gap, not a blocker.
- **R2-15 (nit). Same refusal on two cards never becomes a lesson when task ids contain letters.** Re-ran
  f_lesson_ids.py via the runner tick and it exits 1. Ids 31 and 32 give a lessons card, while T21 and T22 give none.
  learn.normalise replaces only bare digit runs (\b\d+\b), so 't21' and 't22' stay in a reason such as 'outside the
  paths of task T21' and the groups never match. ID_RE allows alphanumeric ids, and the docs promise a lesson for the
  same miss on two cards. The effect is narrow, limited to refusal …
- **R2-20 (gap). The factory puts the old queue's label back on a change whose own observation says 'would have
  failed'.** In mergejob.process the unsaid/recheck branch calls hand_over whenever nothing is missing. It never looks
  at the observation's state. The first-pass observe path guards with 'not (reason or missing ...)', and hand_over's
  own docstring says 'an approved, passing change'. The reproduction runs through machine passes. The old queue's
  workflow stripping the label is ordinary. The label then comes back while …
- **R2-21 (gap). Every machine pass re-posts two alternating factory/merge statuses for a change handed to the old
  queue, so machine --loop never goes idle.** hand_over does post_once('handed to the old queue (label X)') and then
  post_once('handed to the old queue'). The second always replaces the first, so each pass rewrites both. result.acted
  is True every pass and the status count grows by 2 per pass. machine.loop reads ACTIVITY for its idle rule, so it
  never returns 'idle'. Any project with old_queue_handover on and an approved change hits it through machine --once
  or …
- **R2-25 (blocker). One flaky red of main during the observe window leaves a card stuck for ever.** Reran b01 in my
  copy: exit 1. factory/main reads 'unstable: failed once, passed once' (success), yet factory/grader stays 'pending:
  not run: main red' on the spec PR for 30 passes and spec_checker never runs. The red-main branch in
  mergejob.machine_once writes GRADER pending for every factory PR even in observe mode. It is never replaced, because
  observe-mode process() posts only factory/observe. That contradicts …
- **R2-27 (nit). cutover --back refuses with the wrong reason while settings on main are garbled.** Reran b05:
  `cutover` says '.factory/config.json on main is not valid JSON', but `cutover --back` says 'the page's issue is not
  recorded on main: run set-up again', which points the owner at the wrong fix. The message is wrong, but the effect
  is small.
- **R2-28 (nit). cutover --step N ignores N once earlier steps are done.** Reran b09: exit 1. `--step 1` answers about
  step 6. run() only refuses N greater than done+1 and otherwise checks the next step. docs/COMMANDS.md says '--step
  N: The step to check'. Minor mismatch with the docs.
- **R2-73 (nit). learn skill tells agents to cite pull requests in a lesson's seen part; the code writes and checks
  cards.** Reran. skills/flow/learn.md writes '(seen: #<pr>, #<pr>...)' while learn.py's form is '(seen: #<card>,
  #<card>; ...)' and PRD P16 says two different cards. Card and PR numbers differ, so an agent following the skill
  cites the wrong kind of number. The wording mismatch is real and minor.
- **R2-64 (nit). Dead functions: sfk/codemap.read_first and codemap/query._lines.** The repro ran and exited 1. My own
  search finds no caller of either function anywhere in scripts/ or tests/. The only other hit for _lines is an
  unrelated local variable. The dynamic dispatch in sfk/codemap.ask is by getattr on the codemap package, with no
  caller passing either name. docs/MODULES.md says a thing no step needs is removed. It is harmless.

### For builder 20: the readers of languages other than Scala

- **R2-46 (blocker). A string holding a slash-star opens a block comment: every import after it is lost.** Reproduced
  through factory map build/reach: a.ts and b.ts record 0 imports and reach says 'none found' with no caveat.
  rules.py:17 blanks /*...*/ over the whole text, so a string like "src/**" or a glob swallows later imports. The
  reader is documented as crude, but the silent loss is real and common in JS/TS.
- **R2-47 (gap). Slash-star strings with no closing star-slash make the build quadratic in file size.** Reproduced:
  123 KB takes 2.7 s, 247 KB takes 8.7 s (ratio 3.3 for double size). Same non-greedy block-comment regex with no
  terminator; quadratic by construction.
- **R2-48 (gap). Hand-written file taken for generated because of a comment in its first five lines.** Reproduced via
  map build and reach. GENERATED_HEAD matches 'generated from' and 'do not modify' in any comment or docstring line,
  so hand-written files lose names and imports; INTERFACE.md also says ten lines while the code reads five. It is a
  deliberate heuristic and the false positive is narrow, so gap rather than blocker.
- **R2-49 (blocker). Copy rule ignores the documented 10-line minimum: any identical non-empty file is a stub with no
  imports.** Reproduced: b/index.ts (1 line) is recorded copy_of a/index.ts and reach of b/impl.ts says none found.
  INTERFACE.md line 190 says a counted file of 10+ lines; common.generated_or_copied only exempts the empty blob.
  Identical one-line barrel files are common.
- **R2-50 (gap). A copy of a file beside different neighbours loses its own relative imports.** Reproduced: b/main.ts
  (16 lines, same bytes as a/main.ts) is a stub; reach of b/helper.ts says none found. The doc's reasoning ('its
  original has them') is false for relative imports, and the output shows no caveat on the helper. This is within the
  documented 10+ line copy design, so gap not blocker.
- **R2-51 (gap). Go package import gives edges to only the first 50 files of the package.** Reproduced: resolve.py:140
  caps sorted(set(found))[:50]; reach of the 60th file says none found with no cut notice or cannot-tell. Go packages
  over 50 files exist.
- **R2-52 (blocker). tsconfig with comments, trailing commas, a BOM or an extends is ignored and its alias imports are
  called libraries.** Reproduced for comments, BOM and extends: resolve.py:162 uses json.loads and skips on
  ValueError. Alias imports become 'external', limits.imports shows share None, trust 'ok', unresolved 0. tsc --init
  output has comments, so this is the normal case.
- **R2-53 (gap). tsconfig alias picks the wrong file: last target and shortest pattern win.** Reproduced: '@/x'
  resolves to stubs/x.ts (last target) and '@/lib/y' to src/lib/y.ts (shorter pattern). In resolve.py the inner target
  loop overwrites best, and equal-length bases keep the first pattern, not the longest.
- **R2-54 (nit). C include picks the first config.h by path, not the includer's own module.** Reproduced: b/src/x.c
  links to a/include/config.h while b/include/config.h exists; the Python resolver prefers the nearest, the C one
  takes the first by sorted path. Wrong edge, small impact.
- **R2-55 (gap). A test is credited by name to three unrelated files of a common name.** Reproduced: testmap.cover
  takes mirror score best=0 for five unrelated index.ts files and credits the first three [:3], so three areas show
  has_tests. INTERFACE says the name match is 'beside or mirroring', and a zero mirror score is neither; the cut is
  arbitrary and understates risk.
- **R2-56 (gap). A symlinked module hides its importers.** Reproduced: the import records the link path app/linked.ts,
  which is skipped as 'link'; reach of shared/real.ts says none found without a caveat.
- **R2-57 (gap). A submodule is never named; it is left out as 'generated, copied in, too large or not text' with 0
  lines.** Reproduced: owner text counts the gitlink under a reason that is untrue of it, and 'about 0 lines at full
  size' feeds the task line measure. Submodules are common in real projects.

### For builder 10: the gate proof

- **R2-29 (blocker). Gate proof plants faults in only the first three areas.** Ran it: faults went into p0, p1, p10
  while the tests cover p3*, and set-up refused with 'Your tests still pass...'. The cause is in sfk/gates.py: the
  proof loops over areas[:3] only. Set-up on an existing project is a normal entry, so the owner cannot finish and the
  advice is wrong.

### For builder 12: the kit's use of the map

- **R2-58 (gap). A map that cannot run is silent in the default setting (auto) on an adopted project.** Reproduced:
  codemap.on() makes auto on for an adopted project, but plan_problems adds the 'map could not be built' problem only
  when cfg.get('map') == 'on' (codemap.py:162), and ask() swallows every exception. SETTINGS.md says auto is on for
  adopted and that a map that cannot be built is refused under on. The repro's missing reader folder is a broken
  install, so a gap, not a blocker, but any reader exception takes …
- **R2-59 (gap). A mistyped map setting ('On', 'yes', 'true') is accepted and acts as off.** Reproduced: no validation
  of 'map' anywhere (grep), codemap.on() returns False for any other text, and the plan check passes a task naming a
  nonexistent file. SETTINGS.md says the value is on, off or auto.

### For the writers

- **R2-69 (nit). docs/FORMATS.md says a path that names no file is refused by plan check, but a new project's plan
  check accepts it; the creates row is also listed twice with conflicting text.** Reran. A new project's plan check
  passes a path that exists nowhere. SETTINGS.md `map` says the map is not used on a new project, but FORMATS.md
  states the refusal unconditionally. FORMATS.md also has two `creates` rows (lines 114 and 117) with different text.
  The doc drift is real and the impact is small.
- **R2-71 (nit). Broken README anchor in docs/FAQ.md.** Reran. FAQ.md line 20 links ../README.md#how-it-works. README
  has no 'How it works' heading; its headings are 'The flow in one line', 'The steps' and so on. The anchor goes
  nowhere.
- **R2-72 (nit). README states a test count the shipped kit does not have.** README line 229 says the last landing
  held 2,227 passing tests. No test or script holds that number, and the shipped kit discovers 2,806. It is a stale
  figure presented as fact in the 'where it stands' section.
