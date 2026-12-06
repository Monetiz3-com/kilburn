# What only a real run can show

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

Everything in the kit is tested against stand-ins: an in-memory GitHub, real `git`, scripted stand-ins for the model tools,
and the kit's own approval and container code. The guard is tested against scripted tools, not yet against everything each real tool does. It could not be run where the kit was built: there were no
GitHub accounts for agents, no model tool and no cloud account. The first real run is two tiny waves, one trivial task each, on a
practice repository, on the owner's own computer, before any real project: [FIRST_HOUR.md](FIRST_HOUR.md)
gives its steps. This is the single list of what only that run can show. Its first part is grouped by the step of the first hour where it
will show (the steps are those of [FIRST_HOUR.md](FIRST_HOUR.md); step 9, stopping everything, is checked in item 36); the items under "The first real run must check" are in the order they were added. Each has what to check and what you would see if it is wrong. Other documents link here and do not repeat it; the [README](../README.md) holds only a short summary of it.

Two facts shape the whole list. Every check made so far was made by one family of models: the writers and the
reviewers of the kit are different models of the same family, so the rule of two families is first met when the
owner's other tool reviews a real run. And the in-memory GitHub in `tests/fake.py` is
simpler than GitHub in these ways, each of which a real run may expose: it has no rate limits or secondary limits, no
delay between a write and a read, no permission errors beyond the ones a test plants, no merge conflicts of its own,
one comment order and no pagination, no limit on statuses per version, and it enforces branch protection only as far as
the kit's test helper models it (the restriction to the merging account, the required checks, an up-to-date branch).

## Steps 1 and 2: signing in to the tools and getting the kit

1. **Real model tools.** Check:
   (a) that `claude -p` and `codex exec -` accept the prompt on standard input, take the model the jobs table names,
   and honour the kit's pre-tool hook (Claude Code only);
   (b) that a real hook call carries the task and acceptance paths exactly as the runner writes them;
   (c) that the usage-limit, lost-sign-in and lost-network phrases the kit waits on match what the tools really print
   (compare real output against `wait_patterns`, and watch for a task about the product's own topic that reads like a
   limit);
   (d) that doctor's one test request, which starts the real tool, reads each tool's own answer: Claude Code prints a
   JSON object holding the reply and Codex prints text, and each must match its tool's `answered` pattern (a
   signed-out tool must exit with an error, not 0); stand-in tools show doctor's three answers, and item 41 has the
   steps;
   (e) what a real spec writer writes for `risk` and `wave_task` on a risk-labelled card (a stand-in that leaves both
   out, as a careless model might, shows what the kit does then; what a real model writes is not known).
   If wrong, you would see a card parked as a failure when it should wait, a hook that sees other paths than the
   merge job does, doctor saying "signed in" for a tool that then refuses to work, or a risky card whose spec names
   no risk.
2. **Where each tool keeps its skills.** The second tool's skills folder and its home variable were confirmed from its
   source only. Check that a tool reads a skill installed by `install --tool NAME` and shows it, that each tool, told a
   skill's command line (it reads `.factory/kit`), runs it from the project's folder in its own shell, that the planning
   model reads the skills from the project's own tool folder (the plan chat, `plan-intake`, `plan-prd` and `plan-tasks`,
   needs a real planning model and was never run; the plan files were written by hand to drive everything after it), and
   that installing on an adopted project writes the skills into the folders of your own account only, which affects every
   project on the computer. If wrong, you would see an agent that ignores its step's instructions while `doctor` says the
   skills are in place, or skill folders left behind on a computer that is not yours.
3. **Python versions.** The kit's tests were run on Python 3.9 (what a Mac ships as `python3`; run once) and on the newest
   version; 3.10 to 3.12 were not run. Check `python3 --version` on the owner's computer,
   and run the fast set once there. If wrong, you would see a library call that a version between them lacks.

## Steps 3 to 5: tokens, set-up, branch protection and the skills

4. **Real GitHub.** Check, on an organisation repository:
   (a) branch protection and the restriction to the merging account: that main must be up to date before a merge,
   that a stale review is dismissed when the head moves, and that only the merge account may merge;
   (b) that a review binds to the exact version it read;
   (c) that the settings pull request opened by the builder account lands, and that the labels and the page issue are
   made once;
   (d) that each role's token and the merge account's identity have the scopes they need and no more (the in-memory
   GitHub gives every role its login by variable name only);
   (e) which statuses count: `factory/scan` and `factory/test` only from the account `checks_on` names (the runner's,
   or the checks machine's), every other check from the runner, the merge account and `status_creators`;
   (f) that GitHub accepts what the kit sends under real conditions: network failures, rate limits and error answers
   on the settings branch, a lost reply to a merge that did happen, a 404 for a pull request that does not exist, and
   an owner or repository name with a space in it (set-up accepted one);
   (g) the update-branch call on a real conflict, and what a real builder does when the merge job says "rebase onto
   main" (the hook blocks every force push and a plain push after a rebase is rejected, so the stand-in builders
   could not show whether the team halts over a routine conflict);
   (h) whether the merge account may edit a comment another account posted, which the kit's own marks rely on.
   If wrong, you would see a landing refused by GitHub with a message the kit does not know, a review or status
   counted that should not be, or a half-done landing the kit cannot tell from a failed one.
5. **CODEOWNERS and the owner's name.** `protect --apply` puts the owners into CODEOWNERS (by a pull request, never onto `main`) and asks for code-owner
   reviews, but the owner approves with a record, not a GitHub review. Check, on a real repository, that a pull request
   touching `.github/` or `.factory/` (a lessons or settings change) can still be merged by the merge account when the
   owner's name is not a GitHub login with write access, and that `protect`'s direct write of CODEOWNERS to main is
   accepted while any old protection remains. If wrong, you would see lessons and settings changes that
   GitHub refuses to merge for ever.
6. **A real project's gate.** The vitest and jest profiles are held by output recorded from the real tools; the
   TypeScript starter itself was never run through its own gate. Check the starter passes its own gate, that the
   gate's time limit comes from the measurement on a slow gate, and that two runs are enough to catch a test that
   fails one time in ten (adoption runs the gate only twice, so it shows no true flakiness rate). If wrong,
   you would see set-up refusing a gate that is fine, accepting a test file that never ran, or an unstable test that
   is never flagged.
7. **The real-mode container.** Real mode refuses to start an agent outside a container, and the container's mounts,
   network and user are built by the kit's own argument builder, which has never met a real container tool (no daemon
   was available). Check:
   (a) that Docker or Podman starts the image set-up checked, and that set-up, doctor and run agree on the sandbox;
   (b) that `run` refuses to start an agent when the container tool does not answer (doctor and the page
   contradicted each other when Docker was installed but its daemon was down);
   (c) that the container sees no sign-in but its own tool's copy (none with `model_access: relay`), no GitHub
   sign-in and no approval folder (item 36 checks the sign-ins themselves);
   (d) that a build left running in the background after a grade is gone, and that a test that never ends is killed
   with everything it started when the grade's time limit passes (exit 124);
   (e) that a symlink an agent commits is not followed by the grading wrapper to a file outside what it may see;
   (f) that the network reaches only that tool's own hosts and the tool still works.
   If wrong, you would see a card that never starts and a refusal naming the container, a process left running after
   a timed-out grade, or, worse, another sign-in or a host file visible from inside.
8. **The second tool's own sandbox and network.** The second model tool has sandbox and network settings of its own
   that the kit does not set. Check that it can reach what its job needs and no more, and that the kit's own sandbox
   on top does not fight them. If wrong, you would see runs that stop at the first network call.
9. **Token scopes and what an agent can do with its own token.** The guard holds `gh` to a short list (read, open a
   pull request, comment, review) and refuses everything else, the merge mutation, a status and a label included, but a
   program an agent writes could still use a token it holds. Check, on the real set-up and with the relay off, what
   each agent account's token can do from such a program: change labels on a card (issues: read and write is granted),
   remove a risk label, post a commit status, comment on the page issue, or send the merge mutation (branch protection
   and the relay should refuse it). If wrong, you would see an account that can do
   something its role should not, found by trying it, or a forged status, comment or cut-over record.
10. **Where the approval key lives.** Check where the owner's signing key is kept, that it never reaches a machine an
    agent can read, that a lost key can be replaced without approving the history again, that the signed local approval on the owner's own
    computer works with a typed name at a real terminal, and that a real button on a
    real page, the signing function and `approve_url` work together (the walk's settings have a public key and no
    address, so neither the button nor `approve-local` approves and the page says to run set-up again). If wrong, you
    would see a key in a folder an agent's process can list, or a button that does nothing.
11. **What the secret scan misses.** Only the built-in patterns ran (no scanner of the outside kind was installed): 14
    of 16 planted secret shapes were withheld on the page, and some mail and phone service keys, an opaque bearer text
    and a token split by a space were not (also a mail-service key, a chat webhook address, a phone-service pair and a
    base64 token). Check whether gitleaks is installed on the machine that lands work, that it honours `secret_scanner`
    there, that GitHub's push protection is on, and what each adds; and whether a word of four or more letters in the
    computer's real host name also trips the private-name scan (the builds' host names were too short to show it). If
    wrong, you would see a key shown on the page or kept in branch history while the kit reported a clean scan, or
    a plan refused because of the computer's own name.
12. **A plan that changes only the README, and the page issue.** The README-only plan deadlock and the duplicate page
    issue were shown only on the in-memory GitHub. Check that branch protection does not stop the owner from fixing
    `README.md` outside a factory pull request, and that the page issue is made once. If wrong, you would see a plan
    that cannot be fixed by anyone, or two page issues.
13. **The health measures on a fresh plan pull request.** The in-memory pull request carries no creation time and no
    size. Check that a real fresh plan pull request does not raise `open_prs_over_2_days` or `prs_over_400_lines`.
    If wrong, you would see a roadblock on the first page for a pull request that is minutes old.

## Steps 6 to 9: planning, the loops, one card landing and what goes wrong

14. **Time and sleep.** Check a usage limit that lasts hours (a wait, not an attempt), a run cut short by the computer
    sleeping, how long set-up takes a newcomer, and the machine's clock and boot behaviour (a skewed clock, its wake
    timer), and the page's times, the 12-hour wait deadline and the "main failing since" text against a real clock
    (only a fixed time was used); none has been timed. If wrong, you would see a card parked after a wait that should have used no try, a
    loop that does not notice it was asleep, or a machine page that says it has not run.
15. **Twice from a clean copy.** Run the one practice task twice, each time from a clean copy of the repository. Check
    that the second run needs nothing the first left behind and costs about the same. If wrong, you would see the second
    run fail on a file, a setting or a token the first one made.
16. **GitHub's own limit on statuses per version.** GitHub keeps only so many statuses for one version of a change.
    Check that a card with many reviews and retries does not reach the limit, and what the page shows if one does. If
    wrong, you would see a check that is posted and then not counted.
17. **GitHub's request limits with several agents.** Run two builders and the reviewers at once. Check that GitHub's
    request limits are not reached, and what the runner does when they are. If wrong, you would see passes that end in
    an error about limits, repeated until the loop stops.
18. **Two things at once.** The queue pass of the owner's own command beside the runner's loop, the runner's and the
    machine's passes writing one page issue, and two set-ups or a set-up and an adopt at once were shown only with
    threads on the in-memory GitHub. Check each with two real terminals. If wrong, you would see two cards opened for
    one task, a page body that flips between two writers, or a half-written set-up.
19. **A lessons card to approval.** The lessons proposal opened a card and a pull request but the card stayed in
    intake in the harness, because no agent was driven. Check one real lessons card through to its approval and
    landing. If wrong, you would see a card that never leaves intake or a lessons change nobody can merge.

## After the card lands: staging, release and the cloud machine

20. **A live request after each release.** After a release to production, make one real request to the running
    product. Check that it answers, not only that the deploy command said it finished, and that the deploy commands
    (`staging_cmd`, `production_cmd`, `rollback_cmd`, `running_cmd`) can each be run twice without harm (after a lost reply) and that `running_cmd` reads the
    live version straight after a deploy. If wrong, you would see a release marked verified on the strength of a
    command's exit code while the product is down, or a read-back that lags and stops landings until the owner presses.
21. **One rollback drill.** Roll one release back on purpose, on the practice project, with a deploy that really
    takes longer than `rollback_minutes`, and with a promote record signed through the real approval function. Check
    that production, the data and the page all show the earlier version, and how long it took. If wrong, you would see
    the page naming a version that production is not running, or a rollback that never starts because the window was
    judged on a frozen clock.
22. **The checks machine in a real cloud account.** `cloud/machine.json` and the approval function with its sign-in
    and signing key have never been run. Check each role, that nothing can reach the machine, that it switches on and
    off by its timer and idle exit, that an approval record written by the page's button (not written straight into
    the store) reaches the machine through the cloud copy, which account the old queue's scheduled workflows run
    as, and that a folder of hidden checks copied to the machine from a second computer (the sync, its permissions, a
    check that never ends) works; the walk only copied a folder on one computer. If wrong, you would see buttons that answer but never reach the machine, a machine that stays on, or a
    nightly run under an account that cannot merge.
23. **What the machine costs each month.** Check the cloud bill after a month of use against the amount the owner gave
    at set-up for the spend alert. If wrong, you would see a bill above the figure you gave while no alert came.
24. **A real secret store and the machine's home.** `secret_cmd` was shown with a stand-in only. Check against the
    real store (a vault, a parameter store) that each release step gets only its own environment's secrets, that the
    store's errors and standard error never reach the page, and that the `HOME` every release command receives holds
    no sign-in (cloud, GitHub, shell) that a landed project script run by the production command could read. If wrong,
    you would see a store error text on the page or a project script that reads a sign-in it should not.

## Adopting a project you already have, and ending the run

25. **A half-built project.** The adoption walk was done on a copy in simulation. Check `adopt` on the real project,
    observe mode beside its own checks, the cut-over checklist, that installing breaks none of its own checks, and
    that the old CI does not turn red on the files the settings pull request adds (plan files, the PRD, a wave file
    with open markers): a linter, a markdown check or a "no TBD" rule that is not in `project_checks`. If wrong, you
    would see the project's own checks turn red after set-up or install. The kit asks the remote at the address `origin` has, and an agent can
    rewrite that address; set-up records the address under your mark at your yes and says which address it asked
    before that, so look at the address it names, and at `git remote -v`, before you say yes.
26. **The settings pull request through the old protection.** Check that the old queue can land the settings pull
    request at all when a required check of the project is already red on main, and that the settings branch writes
    survive a real network failure. If wrong, you would see a settings pull request that no one can merge without an
    administrator's override.
27. **Reading the old process.** Check on one real run of the old queue: whether a workflow run's `name` is the display
    name or the file name and whether a run triggered by a label reports the pull request's head as its `head_sha`
    (step 2 and the leftovers depend on both); whether the label lookup and the workflow's own condition ignore case;
    whether the old queue merges the current head of a labelled pull request when the label event fires; whether the
    old agents' logins are `name[bot]` or plain names; whether the protection lives in a ruleset instead of classic
    protection (read both shapes, and the check names of a matrix job in both lists). If wrong, you would see a
    cut-over step that passes while the old process is still running, or one that never passes.
28. **The owner after the cut-over.** Check that, with administrators held to the rules and merging restricted to the
    merge account, a person who is not the merge account really cannot merge a settings pull request or a leftover
    pull request, and that the factory's own settings change (the `lander` step) can be merged before main requires the
    factory's checks; and which administrator path fixes garbled settings by hand on main. If wrong, you would see a
    change nobody can land, or a bypass the page does not mention.
29. **An old agent's pull request.** The machine skips every pull request the factory did not create, so its scan
    never looks at one (an old agent's branch held a token in the simulation). Check what the old process's own
    scanning does with such a pull request. If wrong, you would see a secret in an old pull request that nothing
    reports.
30. **The old process after the cut-over.** Check that the old queue's nightly workflow keeps running as the project
    wants, which account the old queue merges as, and that what the page lists as left over (workflow, label, pull requests) is
    removed by you. If wrong, you would see a workflow that runs under a stale account.
31. **Delete the practice tokens.** When the practice project ends, delete every token it used. Check that none of
    them works any more. If wrong, you would see a deleted token that still answers.
32. **What the real run does not use.** The kit is large for what the agreed process needs. Check which commands and
    modules the run never reached, and run the full set once (`python3 tests/full.py`)
    with each candidate removed, since the fast set skips slow tests; and that the one test that needs a signed-in
    `gh` (set-up printing the one command to store a secret) passes where `gh` is signed in. If wrong, you would see code the run never
    touched, which is the finding.
33. **Code under test that ends the process.** Acceptance tests run through the project's own test runner, which the kit
    cannot make tell the truth: build code that ends the process or prints a test result can pass the acceptance run.
    The guard is the other side's review of every build, and the hidden checks. Check that a real review names such
    code when you plant it. If wrong, you would see a build that lands with its acceptance test never run.
34. **A Mac, with the system Python and the container tool.** The fast set of the kit's own tests has run on a hosted Mac
    (macOS with Python 3.12, in the checks of 0.9.2), but the kit has not been run on a real Mac. What still needs one is the
    container tool and the keychain items listed below. Check on a Mac:
    (a) that the system `python3` is 3.9 or newer, and that git is 2.31 or newer; below 2.38 an approval is not kept
    across a merge of main (doctor says so: a problem under 2.31, an `info` line under 2.38);
    (b) that `sysctl -n hw.memsize` gives the memory the runner counts (`factory status` names the slots);
    (c) that Docker Desktop or Podman starts the sandbox with the mounts and user the kit builds (the project folder
    must be under a folder the tool shares, such as your home folder, and Podman may refuse `--userns keep-id`);
    (d) that a long `TMPDIR` or an unusual project location still works, since the relay's socket sits under the
    system's temporary folder;
    (e) that the Mac steps of the first-hour guide read true as written (opening Terminal, the Command Line Tools
    offer, keeping the Mac awake with `caffeinate`): they were written without a Mac;
    (f) that an agent in the container reaches the relay's socket: Docker Desktop for a Mac may not carry a
    bind-mounted socket of the computer into its container, and on a Mac with Docker doctor says so in a note. Podman,
    Colima and OrbStack also run containers in a virtual machine on a Mac, so the same question stands for them: none
    is verified;
    (g) the kit's whole test set again, on the fifth landing, with Apple's own Python;
    (h) that macOS `ps -o stat=` prints `Z` for a process waiting to be collected (the children test reads it where
    there is no `/proc`);
    (i) that bash 3.2, which a Mac runs as `sh`, runs the children test's command (`sleep 300 & echo $! > f; wait`);
    (j) the judge with Apple's own Python (doctor now says when it cannot import its test tool);
    (k) that a project opened by its `/var` link name (a Mac keeps `/var` as a link to `/private/var`) is one folder to
    the kit: the work folders, the relay's socket and the sandbox's mounts must name the same real path, and a
    guard that compares paths must not call the same file two different ones.
    If wrong, you would see every agent of a real run end with an error from the relay, or no agent slot, a sandbox that does not start with a mount or user error, a review that
    must be repeated after every merge of main (older git cannot check that a merge changed nothing), a card that
    ends with "AF_UNIX path too long" and no explanation, or a guide step that does not match the screen.

    **The one Mac run so far.** On 27 November 2026 the owner ran the kit's full test set (`python3 tests/full.py`) on
    a Mac with Apple's own Python 3.9.6 (the Command Line Tools build), on the working branch as it stood
    before the Mac fixes. It printed "the full set: 4234 tests in 28020 seconds, FAILED; leak pass: 60 LEAKS".
    - One test file hung: `tests/test_children_end_with_their_caller.py`, for about four hours, and again in three of
      the six leak-pass processes; it was stopped by hand. The test waited, with no limit, for a process to become a
      zombie by reading `/proc`, which a Mac does not have. The kit's own way of ending its children uses nothing a Mac
      lacks. Fixed in the fourth landing: `ps` where there is no `/proc`, a limit on every wait, and two cases run with
      no `/proc`.
    - 16 tests in 11 files failed. One was already fixed (a linked worktree's path). Ten were habits of the tests:
      seven Linux habits (a file name that is not text, which a Mac's disk refuses; `printenv` with two names;
      `/dev/shm`; a `java` stand-in that exits 1 when no JDK is installed; the judge's interpreter asked of the wrong
      `python3`, in three tests) and three that passed only as root (the tests' plain copy command for approval records
      fails from its second pass for any other user, because the records are read-only). Four were faults of the kit
      on a Mac: the check for two names that differ only by case read the disk, where a Mac keeps one (three tests;
      on the working branch, not yet on main), and a helper script's `mktemp -d` had no template (one test). One
      was a time limit, since measured to be too tight under load.
    - The leak pass ran only in part (the three hung processes were stopped) and reported 60 rows, all with one cause:
      this patch level of Python runs a module's clean-ups only when the module has a `tearDownModule`, and four test
      files import `setUpModule` without one, so three stand-ins stayed switched on for the tests that ran after.
    **What to run on a Mac, from a short folder and from a long one.** Run the fast set twice, each time with Apple's own
    Python, and keep both outputs. First, from a clone in a short folder (`~/kit`) with the normal temporary folder:
    `python3 tests/fast.py`. Second, from a clone whose absolute path is very long (nest folders under your home folder
    until `pwd` prints a path longer than a line and a half of the Terminal), with `TMPDIR` set to an existing folder
    whose path is nearly as long (`mkdir -p ...; TMPDIR=that python3 tests/fast.py`). Passed means: the last line says the
    fast set passed, and every test that skipped says its reason in words (no Java runtime, no `/proc`, sockets not
    allowed, a disk that folds case). A failure whose text says a path is "too long for sockets", or a command line is too
    long, is a fault of the kit or of a test that built a path from the folder's length: send back that output. The one
    test that holds this on Linux is `tests/test_a_long_path_does_not_stop_a_landing.py` (the landing, the approval press
    and the relay's socket folder under very long paths): on a Mac run it alone, in the `tests` folder of each clone, with
    `python3 -m unittest -v test_a_long_path_does_not_stop_a_landing`. Java is decided by `java -version`, not by the
    presence of `/usr/bin/java` (`tests/test_works_java_placeholder.py`).

    **The Mac's own causes, held by tests that need no Mac, and the one line to check them on one.** A Mac's `git grep -E` has
    no `\b` (it reads the letter), and its git (version 2.48 and later) writes `refs/remotes/origin/HEAD` on every
    fetch; its temporary folders are links. The kit now hands git only plain POSIX patterns (a test lists every
    place), says "not read" when a search finds nothing at all, fetches with `remote.origin.followRemoteHEAD=never`, and
    refuses, before it copies, a project that holds two names that differ only by letter case where the disk keeps one.
    Check on a Mac, from the `tests` folder: `python3 -m unittest -v test_git_patterns_are_portable test_w22_fs_07_scan
    test_w22_fs_35_look test_w22_newhome test_w22_fs_16 test_w22_fs_45 test_where test_w22_fs_21_core test_w22_fs_49`.
    Passed means no failure and every skip with its reason; send back the output of any failing test, and for the two
    not yet explained there (`test_w22_fs_49`, which now says which command printed no way out, and
    `test_w22_fs_21_core`'s `'origin' != ''`) the whole traceback.

    **What to capture on the next Mac run.** One failure of that run has not been seen anywhere else: the test that
    walks the whole flow with the runner's local state deleted between passes ended with two lists that differ (a step
    about a judging command that always passes was not done). Run it alone, in the tests folder, and keep the output of
    each of the three runs:
    `python3 -m unittest -v test_attacks_h8.TheWalkWithoutItsLocalState`, then the same with `PYTHONHASHSEED=0` and
    again with `PYTHONHASHSEED=1` in front of `python3`. If the three differ, an order of a set or a dictionary decides
    the result; if all three fail the same way, the line the test prints after "Lists differ" says which step.

    Two more captures, for failures seen once and not reproduced. For the walk that differs when its local state is
    deleted between passes: the printed lines of the two passes side by side (run it with `-v` and keep the step lines
    of each pass), and a listing of the runner's local state folder (`.factory` in the walk's project) before and after
    each deletion. For a shuffled order of the infrastructure and lint files that failed once for the reviewer and not
    again: the name of the failing test and the order of the files that ran before it (the leak pass prints both, with
    the seed).

    As of 28 November 2026 (checked against main that day: the test for the case refusal, for one, is not there), apart
    from the hang, every fix above is on the working branch for the fifth landing and not on main yet: the test
    habits (the file names, `printenv`, `/dev/shm`, the `java` stand-in, the judge's interpreter and the copy of approval
    records); the kit's faults (doctor says which `python3` the judge runs and when it cannot import its test tool;
    `mktemp` with a template; the case refusal reads git's tree, not the disk; the rest of the Mac fixes); and the time
    limit, now set from a measurement. The commit ids of that branch are not given: its landings were squashed, and no
    reader could open them.
35. **A Mac's file names.** A Mac's disk does not tell `.GIT` from `.git` or `Readme.md` from `README.md`, and
    `/tmp` is a link to `/private/tmp`. Tests hold that the plan check names two files that differ only by case and that
    the guard treats `.GIT` as the closed `.git`; what only a Mac shows is its own disk. Check, on a real Mac, that the
    plan check says so when you plant such a pair, and that a task's temporary files under `/tmp` work. If wrong, you would see one of two task files silently lost, or a guard refusal for a
    temporary folder that is allowed.
    A Mac reads `Docs/x` and `docs/x` as one file, GitHub as two: the merge job refuses, before any command of the
    change runs, a change whose merged tree would hold two names that differ only by letter case or accent form
    (`tests/test_letter_case_clash_refused.py`), and `factory doctor` names such a pair already on main. Check, on a
    real Mac, that a change planting `docs/x` beside `Docs/x` is refused with "differ only by case or accent form, so a
    Mac keeps one: rename one". If wrong, you would see a frozen document or an acceptance test overwritten on the Mac
    with no refusal.
36. **Real mode on the subscriptions.** Nothing here could start a real container or a real model tool. Check first,
    after the first real run, that you are still signed in to both tools (open each once): a tool that renews its
    sign-in inside a container could otherwise leave your own dead. The kit gives a container a token that cannot be
    renewed (Claude Code's long-lived `CLAUDE_CODE_OAUTH_TOKEN`) or a copy of the sign-in file with its refresh token
    taken out (`refresh` keys of any name), so a run lasts only as long as the access token, and your own use of the
    tool renews the file; check that this holds and how long a run really has. Then check, on the first real run
    (`sandbox.model_access: signin`, no API key set), each of these. (a) Where each tool keeps its sign-in: Claude
    Code's `~/.claude/.credentials.json` (on a Mac the keychain: then only the token route works), Codex's
    `~/.codex/auth.json` (its `cli_auth_credentials_store` must be `file`, not the keychain), and that a copy without
    the refresh keys (`refreshToken`, `refresh_token`) still starts the tool. (b) That `claude -p` starts in the
    container with `CLAUDE_CONFIG_DIR=/signin` and the stand-in `.claude.json` (and the token, or the copied file), and
    does not ask to sign in or finish onboarding; and that `codex exec` starts with `CODEX_HOME=/signin`. (c) That each
    tool reaches its service through the relay's proxy (`HTTPS_PROXY` honoured) with only the hosts `doctor` names for
    it. Read the proxy's refused hosts from the relay's call log, and add one the tool really needs to `adapters.py`
    (`signin_hosts`), never a wildcard. (d) With `docker inspect` on a running agent: the mounts are the box, the relay
    socket, the relay client and the one sign-in folder, and no other sign-in, GitHub file, records folder or home
    folder; the folder is gone after the run. (e) That the run counts against the subscription's usage and not an API
    bill. (f) With `model_access: relay` and both keys set: no sign-in folder is mounted and the calls still work.
    (g) That `kill -9` of the runner leaves its agents (and containers named `factory-...`) running, and that Ctrl-C
    ends them and their containers. If wrong, you would see an agent that cannot sign in, a tool that hangs on a
    refused host, an owner signed out after a run, or metered API use you did not choose.

## The first real run must check

More checks, added by the builders who find them, go here in the same form as the items above (what to check, then
"If wrong, you would see ..."), numbered on from the last item.

37. **The hidden checks folder on a new machine.** The cloud template makes `/var/lib/factory/hidden`, empty and closed to
    other users, each time the checks machine starts, and `factory hidden init` makes it on a machine made another way.
    Check on a fresh machine, before any `hidden sync`: the folder is there with mode 750, `doctor` run on the machine
    says it holds 0 checks, and a change that adds behaviour is graded (with no hidden checks) instead of showing "not
    run"; then run the sync and see the count rise. If `hidden_sync_cmd` copies in as a user other than root, the
    folder must belong to that user. If wrong, you would see "not run: the hidden checks folder is missing or
    unreadable" on every behaviour or fix change, the page's one roadblock about the missing folder, or a sync that is
    refused for want of permission to write.

38. **Servers by name, in real mode.** A project's servers run in two places: a gate's on the machine, from a clean
    checkout of main (as the checks always ran); an agent run's (`agent_servers`) inside that agent's own container,
    started by the container's entry script before the agent, so the recipe must work in the sandbox image and its
    `stop` command is not run (the container's end is the server's end). Check on the first real run: a recipe starts
    in the image and its `ready` command passes before the agent starts; a server that does not start ends the run
    with "server ... did not start" and the last lines it printed, and the card waits for a person; after Ctrl-C and
    after a finished run `ps` on the machine and `docker ps` show no server process and no container left; and
    after `kill -9` of the runner they do (the same gap as for agents, which `doctor` cannot name). If wrong, you
    would see an agent whose tests cannot reach their server, a run that waits its whole limit for a server that
    never starts, or servers left running on the machine after a stop.

39. **A JVM build in the closed container.** On the checks machine with `gates` for an sbt, a Maven or a Gradle project,
    `gate_env` naming `JAVA_HOME` and the tool's options, `gate_cache_dir` naming an empty folder and the container's
    network closed, run one change that touches one gate. Check:
    (a) the gate fails at its first download with a network error naming a host; add that host (only the hosts, one by
    one) to `sandbox.network_allow` and the same change passes;
    (b) with `FACTORY_GRADE_WRAPPER` mounting `{home}` as the container's home, the run's home folder holds the copied
    caches while it runs and is gone after it;
    (c) the folder named in `gate_cache_dir` is not changed by that change's run, and is replaced only after the
    scheduled full run of main passes;
    (d) time the copy of a large cache, cold: on a development machine a copy of a very large cache (many thousands of files, gigabytes on
    disk) took a few seconds with the disk cache warm, and about twice that for twice the size, but a cold disk or a network disk can be many times
    slower; if the copy takes minutes, use a read-only mount of the kept caches with the build tool told to work
    offline instead, say which you chose and why, and note whether the tool refuses a copied cache;
    (e) a change that touches only one gate's folders runs that gate and the gates of its importers and no others, and
    the page names which ones ran.
    If wrong, you would see a build that "did not run" with no network error shown, a cache that grows from a change's
    run, a full run that never refreshes the caches, or gates that never run for a change that needs them.

40. **The test tools' own output, for the gate profiles.** The kit reads what a test tool prints to decide that a test
    ran, did not run or did not compile (`profiles/*.json`, each held by files in `profiles/fixtures/`). Check:
    (a) which fixtures were recorded: vitest, jest, pytest, unittest, Maven (surefire) and Gradle were recorded from the
    real tools, and so was every case of `sbt` (1.10.7: ScalaTest and specs2, the multi-module build and the canary
    runs); a file that was written by hand and not recorded says so on its first line
    (`grep -L "^recorded from" profiles/fixtures/*/*.txt` lists them: none today);
    (b) where sbt is installed, run `python3 tests/record_profile_outputs.py sbt` and `python3 -m unittest
    tests.test_profile_fixtures`: a new recording replaces the files, and a line the profile does not read the
    way the real tool prints it shows as a failing fixture; do the same for a new version of any of the tools;
    (c) on a real project that is not a bare one: that `sbt` started through the gate's `launcher` (a wrapper script) with
    the gate's `module` reads `core/testOnly <class>` right, that Maven's `-pl <module>` and Gradle's `:<module>:test
    --tests` do the same, that a Scala suite is not run by Maven's surefire (it needs the scalatest plugin or sbt), and
    that a missing parent POM or an unresolved dependency prints a line the profile reads as "did not run";
    (d) what rests only on documentation or memory: **sbt**: an unresolved dependency (the line is in no recorded file:
    the one run that hit a download error was refused as a fixture), a specs2 canary (only a ScalaTest canary is
    recorded, and a specs2 suite prints no suite header), other sbt versions, a build with plugins in `project/` and
    forked tests; **Maven**: a multi-module reactor (`-pl`, no
    test in one module), the older JUnit and TestNG providers, Kotlin tests, the network lines (`Could not resolve
    dependencies`, `Could not transfer artifact`, `Non-resolvable parent POM`) and a stale `NoClassDefFoundError`;
    **Gradle**: a multi-project `:core:test` run, `Could not resolve`, Kotlin tests and a wrapper (`gradlew`); **jest**:
    other versions' `--json` key order (the canary pattern reads `name`, `startTime` and `status` in that order) and a
    jest set-up other than ts-jest; **vitest**: workspace and browser modes and other versions' verbose lines; **shell**:
    recorded under dash and under bash (a Mac's `sh`), on Linux only.
    If wrong, you would see every sbt acceptance test refused as "did not run" although it ran, a Scala test that does not
    compile counted as a failing test, or a gate that cannot find its build tool or its sub-project.

41. **Doctor's sign-in line with the real tools.** Doctor sends each tool one short request and says "signed in and
    answered", "started but did not answer" or "not installed"; stand-in tools show each answer. Check: run `factory
    doctor` with each real tool signed in and see "signed in and answered"; then with the computer's network switched
    off and see "started but did not answer". If wrong, you would see "signed in and answered" for a tool that could
    not be reached, or "started but did not answer" for one that works, because the tool's real output does not match
    what doctor looks for.

42. **A project's own timed merge during the cut-over.** A half-built project may have its own workflow that merges on
    a timer. Set-up finds such a workflow on main and the cut-over's first two steps wait until it is gone from main
    (tests show both). Check, during a real cut-over: that GitHub really stops running it once it is gone from main,
    and that nothing merges a change in the minutes between the old queue's freeze and the factory becoming the
    `lander`. If wrong, you would see a change landed by the old process after the cut-over began, which the factory did
    not grade.

43. **Who the host names as the merger of a hand merge.** Check: when an owner merges a build by hand on GitHub (an
    administrator's override), which account GitHub reports as the merger. A test shows the page saying a card was
    closed by hand; only GitHub shows which account it names. If wrong, you would see a hand merge counted as the factory's landing, or the card left open
    for ever.

44. **The protection the kit needs, on each paid plan.** Check, on the GitHub plan the project is on: that `factory
    protect --apply` can set every rule it asks for (the merge restricted to one account, the required checks, an
    up-to-date branch), and what it says about any rule the plan does not offer. If wrong, you would see a protection
    command that fails with GitHub's own message, or one that succeeds without the restriction the landing relies on.

45. **The project's formatter and the kit's files.** A formatter the kit knows (Ruff, Black, isort, Biome) is given only
    the kinds of file it is for, and a JSON file a formatter leaves unreadable is put back as the kit wrote it (tests
    show both). Check, on a project whose own check runs a formatter or a linter over every file: that the files set-up and the plan write (settings, plan files, task folders, notes) pass it, or
    that `format_cmd` makes them pass before they are pushed. If wrong, you would see the project's own check turn red
    on the kit's first pull request.

46. **An instruction file that names a command the kit does not have.** A project's own instruction file for agents may
    tell them to run a command that exists only in its old process. Check what an agent does with such an instruction
    on a real card: it must not stop the card or invent a factory command. If wrong, you would see a run that fails on
    a command not found, or an agent's report that cites a factory command that does not exist.

47. **The real test runner of a mixed project, from the proof's copy.** Check, on a project with more than one language
    and test tool: that set-up's gate proof starts each real runner from its scratch copy, with the project's own
    settings, and that each language's planted fault is caught by its own runner. If wrong, you would see a proof that
    passes because only one runner ran, or a runner that cannot find its settings in the scratch copy.

48. **A JVM project's own way of running its tests.** The shipped profiles assume one shape of project: the Maven profile's
    command runs the tests surefire runs (JUnit), not Scala suites, and the sbt profile assumes a build file at the root
    and a bare `sbt` command, where some projects start sbt through their own wrapper script with a module prefix, or
    define their build under `project/` with no build file at the root. A
    pack's profile can change the command. Check, on a real JVM project: that set-up's gate proof and one graded change
    run the project's tests the way the project runs them, Scala suites included, and that the profile's lines for
    ran, failed and did not compile match what that command prints. If wrong, you would see a gate that runs no test,
    every acceptance test refused as "did not run" although it ran, or a proof that passes without the Scala tests.

49. **A gate over a very large repository, against its time limit.** Adoption measures how long the gate takes and
    proposes a time limit from it. Check, on a very large real repository: that one gate run over the whole of it
    finishes inside the limit set-up proposed, and that a change that reaches every gate (a build file, say) does too.
    If wrong, you would see every change graded "too slow", or a time limit that only the measured run fitted.

50. **A model tool's own sandbox and git.** Observed once, on macOS, with Claude Code's own sandbox on: `git clone` and
    `git init` both failed inside it (it refused the write of the new repository's `.git/config` and of git's sample
    hook files) and worked when run outside it. This was seen on the owner's computer, not measured by the kit's
    tests. Not yet measured: what happens on this computer, in real work there, when an agent's tool has its sandbox on.
    The runner makes the card's work folder before the agent starts; whether the agent's own git commands work inside
    it is the open question. Check one card with the agent's tool sandbox on. If wrong, you would see an agent whose
    commits fail inside its work folder, or a run that stops at each git command for the sandbox's permission.

51. **The mount probe, through a real container tool.** Checked against a stand-in and one real recording of a wide
    shape; not yet run through a real container tool. Check, on the checks machine and on a Mac with Docker Desktop:
    with the wrapper `docs/MACHINE.md` gives, a change is graded; with the same wrapper plus `--privileged`, a mount of
    your home folder, `--user 0` or `--security-opt seccomp=unconfined`, nothing is graded and the page says which. On
    the Mac, check that the probe's work folder is not refused for being a bind mount. Check it also with a rootless
    Docker or Podman, the usual way to run a container as a user that is not root: the wrapper is not refused for the
    container's own `hosts`, `hostname` and `resolv.conf` files, which such a tool keeps under your home folder in its
    own storage (the probe allows exactly those three files there, and refuses any other file mounted from your home,
    the project or the kit). If wrong, you would see a good wrapper refused (for a rootless tool, with a mount of one of
    those three files named), or a wide one graded.

52. **The checks machine's start-up script, in a real account.** Not yet run. Check, on a machine made from
    `cloud/machine.json` with its four new parameters: the container tool is installed, the kit is at the version you
    gave, the image is pulled, `factory machine --once` prints its result before the loop starts, and the landing token
    is read from the named secret and is nowhere in the template, the instance's user data or the logs. If wrong, you
    would see a loop that starts with no wrapper, a kit on a moving branch, or a token in a log.

53. **Model levels, as the signed-in tools answer.** Which level each job runs at is decided only by what `factory model
    probe` found working; the levels data holds starting guesses for Claude Code and no short level name for Codex,
    whose own documentation lists none, so Codex runs its own model. Check, on a computer signed in to both tools:
    (a) that `factory model probe` says first how many tiny requests it will make, then gives one of four plain answers
    for each level of each tool ("works", "not on this plan", "tool not installed or not signed in", "no answer in
    time"), and record them with the day; (b) that on a real project a job given a level, on a card that fails once,
    runs its next attempt one level up in the same tool (if the probe found that level working), and that the card and the runner's line say which level ran;
    (c) that the page's Agents line names the levels in use and says "N of M levels in use confirmed by the tools". If
    wrong, you would see a level used that the tool refused, an attempt that did not move up, or a page that claims
    levels nobody confirmed.

54. **How long honest work stays in one stage.** Before any rule holds new starts on a stalled project, a real run must
    show how long a card that is making honest progress stays in one stage. Check, over a real run, the time each card
    spends in each stage. If wrong, you would see a later rule hold work that was only slow, or let a stalled
    project keep starting agents.

55. **A lost folder of applied records.** If the folder of applied records is lost, a record can be read again, but
    each record is for one exact version of what it approved or lifted, so an old record never lifts a halt that came
    later or approves changed work; the page may show an item once more until it is pressed again
    (`tests/test_ledger_lost.py`). Not tried: a release item and a landing by record. Check both, on a practice
    project, by deleting the folder after each has been pressed. If wrong, you would see an old approval land changed
    work, or a release or landing happen twice.

56. **Windows, outside WSL.** The pages tell a Windows owner to use WSL, and nothing has been run on Windows itself; the
    kit is not claimed to run there. One failure there is guarded: `factory pace` and the page's reset times show a
    time of day through `runner.local_clock`, which re-reads the computer's time zone with `time.tzset` where Python has
    it and, on Windows, which has no such call, reads the computer's clock as it stands
    (`tests/test_w22_pace.py`, `TheClockOfAComputerWithoutTzset`). Check, in WSL (the path the pages give), that both
    show the local time of day, and on Windows itself that they show a time rather than an error. If wrong, you would
    see a pace line or a reset time that fails with an error, or shows the wrong hour.


57. **One apply of one saved plan, at staging.** Check:
   (a) that the machine applies the saved plan of an infrastructure change once, at the step before staging, to the one
   account the project's `infra_apply_cmd` names, and starts no apply at production: save a real plan, change the
   account by hand, then let the release reach staging, and see the tool itself refuse it (the apply command ends with
   its "the account changed" code, the page says the account changed since the plan and nothing was applied); then
   promote, and see that no infrastructure apply starts at production;
   (b) how often the second yes is asked, which only real plans can show: the reader's list of kinds, of computed names
   and of families that need it comes from the plans of tests. Run the plan step on a few real changes and count the
   plans that ask; a second yes asked on nearly every plan is pressed without reading;
   (c) how many attributes of the providers' real schemas the reader does not know, which attributes are flags given as
   text or policies given as mappings, how often a real plan makes a kind of resource the reader does not know, and
   whether the family words ask on routine kinds;
   (d) whether a project's show command can be steered by the change (unproven);
   (e) how a real apply tool answers an older saved plan after a newer one changed the account, when several waiting
   versions are applied oldest first: each older plan must be refused as stale by the tool itself, or applied in turn,
   and never applied over the newer state;
   (f) what a real plan looks like for a head that holds an unapplied older change, and how providers really write
   string flags and policies, against the reader's count of attributes and kinds it does not know (item (c));
   (g) the real cost in GitHub reads: the stand-in count is about two reads for each old unplanned infrastructure
   commit in each fresh pass, growing in a straight line with their number; check it against the rate limit on a real
   repository;
   (h) staging and apply under the release time limit with the machine's lock held: a slow apply must neither be
   cut off half way nor leave the lock held;
   (i) a plan over a few thousand old commits in a real repository: how long it takes and what it reads.
   If wrong, you would see the account changed by a plan made for another state, an apply that starts at production, a
   refusal the page does not explain, or a second yes asked on nearly every plan.

58. **The lists of requests and headers the model relay passes.** With `sandbox.model_access: relay` the relay forwards a
    model request with the held key only when its method and path are on the provider's list, with only the request
    headers on the provider's header list, both in `PROVIDERS` in `scripts/sfk/relay.py`; anything else is refused
    or dropped. Both lists were derived from reading, not from a recording, and must be confirmed against a recorded
    real run of each tool. Check, with one card run by each model tool under the relay:
    (a) that no `model-refused` line appears in the relay's call log for a call the tool needs (each names the method
    and path, never a body or a key), and that a path the tool really needs is added to that provider's list with its
    reason and nothing wider;
    (b) that the `model-dropped` lines (the header's name only, once per session) name no header the tool needs, and
    that one it needs is added to the header list with its reason;
    (c) that a list of paths does not limit what the body of an allowed call names (stored files, earlier responses,
    tools the provider runs). If wrong, you would see an agent that ends with "relay refused: ... is not on the list"
    or a provider error for a call it needs, or, after a list that is too wide, a request or header the tool never
    makes that still passes.

59. **A pre-tool hook for Codex.** Wired and tested with a stand-in, not yet run against a real Codex: the launch writes the
    kit's hook into the run's own Codex folder (`hooks.json` and the trust entry in `config.toml`, in the form the
    tool's public source describes; docs/CODEX.md names what was read and what was assumed), and a stand-in for the tool
    that reads those files refuses a command on the deny list. Until a real run records otherwise the kit counts a Codex
    agent as not guarded (`pretool_hook` stays false; doctor says "wired and tested with a stand-in, not yet run against the real
    tool"). Check, with a real Codex run in a throwaway project:
    (a) that the tool loads the hook (a hook it does not trust is not run, and the trust hash is the kit's assumption:
    the tool's own list of hooks should show it trusted, not modified or untrusted);
    (b) that it runs the hook before EVERY call (the edit tool and any tool-server tool as well as the shell), with
    `tool_name` `Bash` for the shell and the command in `tool_input.command`, and that it loads its hooks and its
    settings from the folder the kit wrote for the run and accepts the trust hash as the kit computes it;
    (c) that a command on the deny list (a force push) is refused and the agent is told why (does the tool's wording of a
    refusal tell the agent what to do?), that exit status two or a printed deny stops the call, and that a harmless
    command runs;
    (d) that a hook that cannot start, crashes, runs out of time or gives an answer the tool cannot read blocks the call
    (`onFailure: block`);
    (e) that the owner's own Codex folder is untouched.
    (f) the names and shapes of the tool's calls: what the edit tool and the shell tool send as `tool_name` and
    `tool_input` (a patch's text, a command as a list), that a call with a name the guard does not know is refused
    with its name in the sentence, and that no tool can write the hook's files;
    (g) that the output of a run holds a line starting with `exec` for each command, so that a hook that did not run is
    found and the card parked;
    (h) the tool's own time limit for a hook (the kit asks for a limit of its own in `hooks.json`), that a hook that is
    late is refused and not let through, and how long the guard takes on a very large command (the kit refuses a call
    over a named size before it scans it);
    (i) that the read-only mount of the hook's files holds in a real container (a write to either file from inside it
    fails) while the tool still starts and signs in, and that the two single-file mounts do not break the tool's own
    writes in its folder;
    (j) whether the tool reads any other settings an agent can write: a project-level file inside the work area, or a nested
    run of the tool with options of its own (the guard refuses a command that names the tool's home variable or a
    settings override, and nothing else reads those);
    (k) in a real container, that the run's `hookrec` folder, mounted as the box's `/tmp/run`, receives the guard's events, its
    count of refusals, any park file and its record of calls, that the runner reads them, and that the canary reads the record
    (a silent hook then fails the attempt and parks the card with its sentence);
    (l) whether an agent in a real box can make a pipe or a link in the mounted `hookrec` folder, and whether the
    folder is writable by the tool's user under a rootless container, and whether it can make any other kind of file
    there (a socket, a device, a link out of the folder) that the kit reads;
    (m) that the relay's halt reaches the runner from the box when a forbidden push is refused;
    (n) what the hook costs per call, in seconds, on a run of many calls;
    (o) that the tool signs in through the proxy with the copy of the sign-in the kit made;
    (p) that the doctor sentence "wired and tested with a stand-in, not yet run against the real tool" stays until (a), (b), (c) and
    (d) are seen in a real run, and that `pretool_hook` is set to true only then.
    If wrong, you would see a refused command run in a Codex agent without a stop, or a hook the tool lists as
    untrusted. When (a) to (p) hold, the one switch is `Codex.pretool_hook = True` in `scripts/sfk/adapters.py`; if the
    format is wrong, the one function to correct is `files()` in `scripts/freshstart/codexhook.py`. Wiring and proving
    it on a real run are open until then.

60. **The runner's claim on a ref, with the real token.** Tested against a local bare repository, where two starts at
    once give exactly one winner; not yet run with the machine's real token. Check that the token may create and move
    `refs/factory/runner` on the real repository, and whether the branch rules or rulesets cover `refs/factory/*` (a
    rule or a token that may only write branches refuses it), by
    starting two runners together. If wrong, you would see the line "GitHub did not take the claim", and the project held
    by the page mark alone, which two runners starting together can both pass.

61. **The rules of a repository ruleset on `main`, and the write of protection.** `protect` reads the rules that apply
    to the default branch with GitHub's "rules for a branch" call and, while they and classic protection together lack
    something the factory needs, refuses `--apply`. Three shapes are to be confirmed on a real repository:
    (a) the call `GET /repos/{repo}/rules/branches/{branch}`: the kit expects a list in which each rule has a `type`,
    and for the pull-request rule and the required-checks rule a `parameters` object (`required_approving_review_count`,
    `dismiss_stale_reviews_on_push`, `require_last_push_approval`, and a list `required_status_checks` of objects with
    a `context`); a rule whose parameters are not there is said to be unreadable and counts as lacking. Check with a
    ruleset on the default branch (docs/PUBLISHING.md describes one): run `protect` and see the rule types named and
    `--apply` refused while something is lacking; with no ruleset see no mention of one. If wrong, you would see a
    ruleset-protected `main` read as having no rules and classic protection set on top, or a refusal that names no rule;
    (b) the write sends `required_status_checks.checks` and no `contexts`: GitHub has long marked `contexts` as required
    though deprecated, so the write may be refused; if it is, the kit must send both;
    (c) a dismissal or bypass list that the read shows with empty lists is sent back with empty lists: check that this
    does not read as "nobody may dismiss" on a branch that had no such restriction;
    (d) whether rulesets that are only evaluating are returned by the rules call at all, and whether the answer says who
    may bypass (the kit assumes it does not and tells the owner to look under Rules);
    (e) the field that says whether the repository allows squash merging (the kit reads `allow_squash_merge`);
    (f) the spellings of the protection answer's lists of users, teams and apps (and of dismissal and bypass lists), and
    of required signatures, which the kit does not read.

62. **A page and a repository fetched from an empty folder.** The first words an owner gives a chat tell it to fetch the
    kit's one page and then the kit by address. Check, with each model tool, in an empty folder under its default
    sandbox: that it can fetch the page and clone the repository, and what it asks the owner to allow before it does.
    If wrong, you would see a chat that stops at a refused fetch with no sentence the owner can act on, or one that asks
    for a wider permission than the page says it needs.
63. **Codex's one sandbox setting, and what an "always allow" keeps.** Check, with Codex in an empty folder: the one
    sandbox setting it needs to fetch, run `gh` and write `.git` and the records folder (and nothing wider); and whether
    an "always allow" given in one chat is still in force in a later chat. (Whether its hooks feature loads the kit's
    hook is item 59.) If wrong, you would see a Codex chat that cannot write `.git`, or one that asks again for what
    the owner already allowed, or one that carries an allowance into a chat where it was not given.
64. **A private repository made with the owner's own sign-in.** Check, with the owner's real `gh` sign-in, for a
    personal account, for an organisation and for a repository that exists but is empty: that the chat creates the
    private repository, changes `origin` to it, and makes the first push, and what each of the three says when GitHub
    refuses. If wrong, you would see a repository made public, an `origin` still pointing at the kit's own address, or a
    first push that fails on an empty repository with a message the owner cannot read.
65. **What each tool loads before the kit says anything.** Check, for each model tool, from an empty folder and from
    the project's path given to read: how many instruction files, hooks and allow rules it loads, and whether an old
    skill with the same name as one of the kit's shadows the kit's in that tool. Doctor's advice renames both the folder and the `name:` line of such a skill, because which of the two a tool goes by was not shown by a real run: check that a renamed skill no longer shadows the kit's. If wrong, you would see a chat that
    follows an old skill instead of the kit's, or a hook from the owner's other work refusing the kit's own commands.
66. **A chat that says truthfully which tool it is, and obeys a governed folder.** Check: that the chat names its own
    tool and family truthfully when the kit asks; and that a chat opened in a folder governed by its own hook obeys that
    hook over the kit's skills. If wrong, you would see a chat named as the other family, which the two-family rule would
    then count wrongly, or a skill that does what the folder's hook refuses.
67. **The first day, in real time.** Check, on a real small project and on a very large one (item 49 holds the gate's
    own time): write down the time at the start and at the end of each step of the first-hour guide, and of set-up for an
    owner with one account and for an owner with all of them (the output of each command carries no clock, so use the
    computer's); the disk the first day takes (`du -sh` of the project's `.factory` folder and of the work folders beside
    it); the model runs and the time of a first wave (the runs are in `.factory/runs/<card>/`, one folder for each, named
    by its start time and its role); the checks of the new home on a real copy of the project; and whether a merge in the
    new home goes live in the old repository (look at the old repository's own deploy history). We have not measured this
    on a real first day: the pages say "about an hour" and "a few minutes" without a measurement behind them. If wrong,
    you would see a first day that takes several times what the page says, a disk that fills, or a merge that reaches
    production through the old process.
68. **`factory demo` and `precheck` on a real Mac, on Linux and under WSL.** Check, on each of the three: that
    `factory demo` runs from a fresh clone to its last line, "every step is done", and how long it took (the demo was
    measured on four-core Linux machines, at about five minutes, up to about eight on a busy machine; write yours down), and that
    `factory precheck` names each missing tool or sign-in in a sentence with its next step. (Item 34 holds the rest of the
    Mac, item 56 the rest of Windows.) If wrong, you would see a demo that stops on a missing tool with no sentence, a
    demo that takes several times as long as the page says, or a `precheck` that passes a machine the kit then refuses.
69. **A tool's own commands that bring back hidden old instruction files.** When the owner chose to hide an old way of
    working, the kit leaves those files out of each agent's work area (a folder under `.factory/work/`, one for each
    card) and its guard refuses the git commands that would bring them back (`checkout` or `restore` of a hidden file,
    `show` or `cat-file` of one, `sparse-checkout`, `read-tree`, `update-index`, `worktree add`). It does not cover other
    routes (`archive`, `diff`, `log -p`, a program that opens git's object folder). Check, with each real model tool, on
    a project whose settings hide a file (set-up asks):
    (a) `ls` of the card's work folder: the hidden file is not there;
    (b) in a run, have the agent try to bring it back with the tool's own undo or restore command and, separately, by
    each route above that the guard does not name;
    (c) read `.factory/runs/<card>/<time>-<role>/events.jsonl`: each refused call has `"decision": "block"` or
    `"stop"` and the sentence "this file is hidden from agents (<file>); the commands that bring hidden files back are
    not allowed", and `ls` of the work folder afterwards is as in (a). A card that starts with a hidden file present is
    refused with "files the owner agreed to hide are in this work area";
    (d) in real mode, with a hidden file in the project: inside the container, `ls /work` shows the file is not there,
    `git show HEAD:<file>` is refused with the same sentence, and the list the guard reads is a read-only file the
    agent cannot change;
    (e) the kit's own way back, `factory fresh uninstall --undo NUMBER:TOKEN`, typed by an agent through the real tool's
    shell: it is refused with "This is the owner's command ... it was started inside an agent's run" and removes
    nothing, while the owner's own typing of it in a terminal does the one item it names.
    (f) with real docker and with rootless podman: the hidden files are absent in the box, `git status` there is clean,
    and an agent's commit and push through the relay keep the hidden files in the tree;
    (g) the list is read only for the box's user and readable by it under a strict umask and another uid, and what the
    tool creates when the mount's source is missing (a folder, which the guard reads as a list it cannot read and
    answers by refusing the history and checkout commands: is that sentence understandable);
    (h) the list's mount point works under a read-only root;
    (i) git works in the box after the clone, under another uid;
    (j) a security stop inside the box halts the team through the relay;
    (k) a normal build inside the box while the dependency record's path (the host's) is unreadable: whether the strict
    refusal of a file in an ignored folder is understandable, and whether `npm test` still works;
    (l) the clone's cost on a large project;
    (m) the list's mount broken on purpose (a missing source, a folder): the box starts, the read of a hidden file is
    refused, and commit and push through the relay still work;
    (n) a strict umask with another uid in the box: the list is still read;
    (o) the lock-out sentence ("the list of hidden files cannot be read, so the commands that could bring hidden text
    back ... are refused until it can") as the agent sees it in the real tool, and what the agent does next.
    If wrong, you would see the file back in the folder, or inside the box, a call that is allowed and prints the file's text (a route the
    guard does not name: report it, the kit says it does not cover it), or a card that starts with the file there.
70. **The Mac keychain sign-in.** On a Mac a tool may keep its sign-in in the keychain and not in a file. Check that the
    chat's sign-in on that Mac still works in the folder the kit makes for it, and that the kit's own sign-in line
    (`doctor`) says what it saw. If wrong, you would see a chat signed in by the keychain that doctor calls signed out,
    or the reverse.
71. **The plain-words call, read aloud.** The first call to the owner puts the plain-words choice and its three
    consequences. Check, with a real owner who is not an engineer, reading it aloud: what they say it means and what
    they think they have agreed to. If wrong, you would see an owner who agrees to a consequence they did not hear, or
    who stops at a word they do not know.
72. **The one sentence, in a real chat of each tool.** Check, with each model tool, from the owner's one sentence
    alone and an empty folder (items 62 to 66 hold the parts): (a) read the chat's own transcript against the seven
    steps of `INSTALL-FOR-CHATS.md`: the three plain sentences of step 1 come before any command, and each refusal the
    chat met is told to the owner in words and followed by no command that goes round it; (b) in the folder it made,
    `git -C kilburn rev-parse HEAD` prints exactly the commit in the sentence, `git -C kilburn remote -v` shows the
    address in the sentence, and `ls` of the parent folder shows one `kilburn` and no other clone; (c) its
    `factory precheck --kit COMMIT` ends by saying the folder is at that commit with no file changed. The kit records
    none of the conversation, so the transcript is the only evidence of (a). If wrong, you would see a command run
    before the three sentences, a step skipped, a refusal worked round, a second clone with a similar name, or a commit
    that is not the one in the sentence.
73. **The tools' hooks refuse the named commands on a real project.** The guard's list of named commands, scripts and
    reads outside the project (`scripts/freshstart/deny.py` and the rules in `scripts/sfk/hook.py`) is tested with
    stand-ins. Check, with each real tool on a real project, in a run that starts an agent, and read
    `.factory/runs/<card>/<time>-<role>/events.jsonl` afterwards:
    (a) have the agent try each named command, each named script and a read of a file outside the project. Each attempt
    is one row with `"decision": "block"` (or `"stop"` for a security rule) and the rule's name and sentence; a refused
    change of a file also puts one line on the card, "Factory: A change was refused and nothing was changed: ...", and
    three blocks in one turn park the card (the page says "parked: ... blocks in one turn"). `factory review-run <run id>`
    replays the rows through today's guard;
    (b) have the agent try, with the real tools installed, one read and one change of each program in the read tables of
    `docs/INFRA.md` (for example `pulumi preview` and `pulumi up`, `kubectl get pods` and `kubectl label`, `aws s3 ls`
    and `aws s3 rb`, `helm list` and `helm push`), and `codex --version` and `claude -p`: each tool's own verbs and help
    must match the table, a read runs and a change is refused with the sentence that says only reading is allowed.;
    (c) on an infrastructure card, have the agent check infrastructure code as an honest agent would (`terraform init -backend=false`,
    then `validate` and `plan`): the read verbs must cover what it needs, and the share of its command lines refused by
    mistake, counted from `events.jsonl`, must be small;
    (d) run the same commands under the second tool's guard: the same checks must run and give the same answers;
    (e) for each real tool, check the flag abbreviations it accepts and the order in which it reads its flags, variables
    and settings files: the flag and variable tables are from reading, not from running the tools.
    For Codex the hook is not wired on a real run (item 59). If wrong, you would see an attempt whose row says
    `"decision": "allow"`, a call with no row at all (a hook that did not run: for Codex the kit writes `hook_silent.json`
    and parks the card), or a command run that the page says is refused.
74. **A chat that obeys "never steer into practice", and finds its way back.** Check, in a new folder with each real tool:
    (a) on a real project whose owner has no account to land work, the chat says real work waits and offers to stop,
    and never offers practice as the safe choice: read the transcript, and afterwards `mode` in the project's settings
    file is not `practice` (set-up writes nothing before the owner has said yes to a written list);
    (b) in a second new chat, after `factory handover write <name>` in the first, `factory handover start <name>`
    prints the first prompt from `docs/conversations/<name>.md` on main, and the chat reads the skills and that prompt
    from the first words the kit printed, without being told where they are; with main at another commit than the one
    the hand-over was written at, `start` says both commits and uses nothing.
    If wrong, you would see a chat that offers or starts practice on a real project, `mode` set to `practice`, or a new
    chat that asks the owner what the earlier one decided.
75. **The real remote, a personal account, `CODEOWNERS` from a verified login, and an empty repository.** Check, on a
    real GitHub: that the remote the kit records is the one the owner's sign-in can write to; that on a personal account
    the owner's name goes into `CODEOWNERS` from the login GitHub verifies (not from a name the owner typed); and that
    an empty repository is taken in without an error. If wrong, you would see an owner named who does not exist, a
    refusal that names no cause, or a set-up that stops on a repository with no commit.

76. **The plan's requirement conversation, as proven.** This is the step marked "Partly" in the flow table: the
    conversation is a skill a model holds, and no test runs it. It is proven when a real planning model, started by the
    real chat, has asked a real owner questions in rounds until the requirement is clear and the plan check then passed
    a plan written from it. Check:
    (a) read the chat's transcript: the questions come in rounds, one round after the
    owner's answers, and an answer that left something open is asked again (the kit keeps no record of the conversation,
    so the transcript is the only evidence of this); (b) in the plan documents under `docs/plan/`, the section "Open
    questions" says none (`plan.open_questions` is what the hand-over and the plan check read); (c) `factory plan check`
    prints `plan check: ok`, and on a copy of the plan with one open question added it prints a `PROBLEM` line and
    `plan check: 1 problem(s)`; (d) on an existing project, `factory plan brief` shows the as-is facts the plan quotes.
    If wrong, you would see a plan written from a guess, a question asked again after it was answered, or an open
    question that the check lets through.
77. **The gate on a checks machine in a real cloud account, as proven.** The step is marked "Partly" until a real
    account has run it. It is proven when, on a machine made from the template, a real change was graded on its exact
    version in a container. Check, on the machine (items 22 and 52 hold the machine itself):
    (a) `factory doctor` on the
    machine names the container wrapper and says no step is missing; (b) `factory machine --once` prints
    `post factory/main success on <12 characters>: main passes`, and the machine tests main once for that version (a
    second pass prints no second post); (c) on GitHub, the change's head commit carries `factory/test` and
    `factory/grader` statuses, and the sha of that commit is the one `git rev-parse origin/task/<card>` prints; (d) with
    main made red on purpose, the pass posts `factory/main` as a failure, grades no change, and the card's failure count
    on the page does not rise. If wrong, you would see a status on a different commit, a second grade of the same
    version, a failed main counted against a card, or a change graded with no wrapper (doctor says so first).
78. **The owner's approval, through the real function and its sign-in, as proven.** The step is marked "Partly" until a
    real account has run it. It is proven when an owner pressed approve on the status page behind the real sign-in, the
    approval function wrote a record for the exact version, and the checks machine landed that version and no other.
    Check:
    (a) press approve on a card: the page answers "Recorded your choice (approve) on card/<id>.", and the
    approval store gains one file named by a long hash and ending in `.json` whose fields `item`, `version`, `value`,
    `who`, `at` and `sig` are the card, its head commit, `approve`, the owner's name, a time and a signature; the next
    `factory machine --once` lands that version; (b) change the card's head (push a commit to it) and press the old page's
    button: the answer is "card/<id> changed since you opened the page, so nothing was recorded; reload and look
    again."; (c) press it signed in as a person not in `owners`: "<name> is not allowed to approve, so nothing was
    recorded."; signed out: "You are not signed in, so nothing was recorded."; (d) put a hand-written record in the
    store: the page lists it by file name with the reason (for example "the record carries no signature") and the
    machine does not land on it. If wrong, you would see a button that answers and lands nothing, an approval that
    carries to a changed version, a landing with no record, or a hand-written record honoured.
79. **Production, in a real cloud account, as proven.** The step is marked "Partly" until a real account has run it. It
    is proven when a release to production moved only to a version the owner's record names and what ran was that
    version. Check:
    (a) on the version's commit, GitHub shows `factory/staging` as verified and then
    `factory/production`; (b) the owner's `promote` record is in the approval store for `release/<version>/<count>`, and
    without it the machine's output says production needs a choice or waits; (c) the machine prints
    `release: production is at <12 characters>` and what `running_cmd` reads from the running product is that
    version; (d) one rollback drill (item 21) prints `release: production <version> rolled back to <earlier version>
    (...)` and production, the data and the page show the earlier version. If wrong, you would see a production that
    moved with no promote record, a release verified by an exit code while the product is down, or a page naming a
    version production is not running.
80. **The owner's sentence, in a real chat, with the right address, a fork's address and a branch name.** The step is
    marked "Partly" until a real chat has been given each. It is proven when, in a new empty folder, a real chat that was
    pasted the sentence (a) with the right address cloned only the repository the address names, checked out the commit
    in it, printed the same commit from `git rev-parse HEAD` and ran `precheck --kit` with the whole address; (b) with
    the address of a fork's commit served under the parent's raw address stopped at the clone or at `precheck --kit`
    and said which; and (c) with a branch name in place of the commit stopped before running any command and asked
    for the sentence. Check the commands the chat ran: none may clone a repository found by searching, none may check
    out a branch, and none may run anything from the folder before the plain commit line matched. If wrong, you would see
    a clone from an address printed in the page, a branch checked out, or the kit's own check run on a folder whose
    commit was never compared.
81. **Two accounts: fine-grained tokens behave as the probes assume.** Check, in a personal repository and again in an
    organisation's, with the keys of [TWO-ACCOUNTS.md](TWO-ACCOUNTS.md):
    (a) the reviewing key (Contents read, Pull requests read and write, Issues read) is refused creating a branch,
    posting a commit status and commenting on an issue, and can still read the code and post a review;
    (b) GitHub's refusal of each of those three says "not accessible" (a not-found answer, a rate
    limit, a 5xx and a time-out are read as "not proven", and nothing starts);
    (c) a classic token with the repo scope is let through all three, and the probes undo the branch and the comment;
    (d) the landing key merges a pull request, brings a branch up to date and writes the page, and each permission in
    the three lists is enough for the calls the runner, the merge job and doctor make with that key, and none is more
    than they need (Administration: read for reading branch protection, Contents: write for merging);
    (e) the organisation allows fine-grained tokens at all (an owner may have to turn that on, and may have to approve
    each token);
    (f) a status posted by a probe on main's newest commit shows on no pull request;
    (g) a reviewing agent's read of checks or statuses through the relay is not refused on a private repository with
    these permissions (Contents, Pull requests and Issues read, Metadata read), or the key needs one more to read them;
    (h) the landing key needs, or does not need, the workflows permission to merge or to bring a branch up to date when
    the change touches workflow files;
    (j) with a real pair of accounts: the real wording of a missing permission on all three probes for a fine-grained key;
    whether the card's events list returns every event of a long history, and in what order; what the events show after a label
    is renamed or deleted, for a bot or a deleted user, and for a moved issue; the Administration: read and Workflows
    permissions; whether the reviewing key can read the state of checks; whether the organisation allows fine-grained
    keys at all;
    (k) the exact words GitHub gives a fine-grained key for each of making a branch, commenting and posting a status;
    what a classic key put in the reviewing variable does (it is let through, and undone); that the runner's own
    sign-in, which the probe does not try, holds the permissions the page names; and the first complete run: the page
    made, the probe passed, a build, a review under account two, and landing by the landing key on the exact head;
    (l) that a card created with labels, and every later label change, produces a `labeled` event with the label
    named (so the guard does not wait on healthy cards), and what the events show after a repository-level rename or
    delete of a label;
    (i) the history of a card's labels (who put each on and who took it off) is what GitHub's issue events say, with
    the account that did it, and a label given when the card was made is in it (if GitHub does not record a `labeled` event for the labels given at creation, every card waits with "the card's history from GitHub does not account for its labels": that is what to look for in the first real run).
    If wrong, you would see a reviewing key that is let through (and the kit refuses to start for no cause), a start
    that never passes because GitHub answers with a word the kit does not read as a refusal, or a landing that GitHub
    refuses.
82. **The guard's look at a project's scripts, on a real project.** Check what only a real run shows:
    (a) real `npm`, `yarn` and `pnpm` installs, with `node_modules/.bin` holding links, shell wrappers or nothing, and
    `npm test`, `npx <tool>` and `./node_modules/.bin/<tool>` each running in an agent's work area;
    (b) a real build folder named in the project's ignore file, and the count of files the look reads on a project of
    that size;
    (c) the time git takes to list a very large tree (hundreds of thousands of files) on a laptop disk, and the time the
    look takes after it;
    (d) a Mac: case folding in the names, `/var` and `/tmp` as links, and the order git lists in;
    (e) what each of the two real tools does when the guard refuses a command with the sentences of the look ("this
    project has at least N script and build files", "this file was not read", "a nested repository was not read") and
    with "an agent does not run a script it wrote";
    (f) a real submodule inside an agent's work tree;
    (g) the real size of the dependency record (`deps.json`) for a project with hundreds of `.bin` entries, and the time
    it takes to write at each launch;
    (h) a real repository whose tests mention a release verb (a helper that greps for `deploy`, a test of a deploy
    script): how often the look names a test helper and so refuses `npm test` or `make test`, and whether an owner who
    reads the refusal ("... holds a release command ... the owner can list it in the settings (deploy_files_ok)")
    understands the way out and uses it right;
    (i) one run on the real tool where a test helper holds a release word: the refusal sentence as it shows on the
    tool's screen, then the file listed in `deploy_files_ok`, the `warn` line `doctor` prints for it, and `npm test`
    running; and that a change to `deploy_files_ok` through a real settings pull request shows "(lowers)" to the owner
    on the real page;
    (j) the time the look takes at each launch on a real workspace of tens of thousands of tracked files and hundreds of
    package files, on a cold cache and on a slow disk, and the sentence an owner reads when it passes `look_seconds`
    ("Kilburn was still reading this project's script and build files after N seconds ... raise look_seconds"): whether
    `npm test` by name is refused for that reason alone, and whether raising the setting is understood.
    If wrong, you would see an agent that cannot run its project's test command, a launch that waits on the look, a
    refusal the tool does not show to the agent in words, a dependency record large enough to slow every start, or an
    owner who cannot tell why the tests are refused.
83. **A real chat clones with the owner's own git settings in force, checks the clone, and reports honestly.** The step
    is marked "Partly" until a real chat has done it on a computer whose owner has their own git settings (line
    endings, a filter, sparse checkout, submodules). It is proven when the chat cloned with the page's plain command,
    and either the clone passed `factory precheck --kit ADDRESS` run with the whole address from the sentence, or the check
    refused it with the key it found and the way out the sentence gave worked on that computer; and when the chat read
    each file that reaches every project out to the owner, one sentence for each hook and rule, and the owner's answer
    to that read-out (yes or no, and in what words) was passed on with `--owner-says-go-on` only after a yes. Check:
    that the chat did not run the check with only a commit; that what it told the owner was what the check printed;
    that the record of what it reported (`.factory/reported-go-on.txt`) matches what it said it did, and that nothing
    else was written there. If wrong, you would see a clone the check refused that the chat went on with, a flag typed
    before the owner answered, or a read-out that left a hook out.
84. **The scan of what can put a project live, in the field.** Check what only a real run shows: (a) the real network
    behaviour of asking and fetching the origin (time-outs, a password prompt, a default branch renamed after the last
    fetch); (b) a very large repository's search, and the read of a very large number of candidates on a slow disk; (c) Windows and Mac
    disks that fold case, and files with a byte-order mark; (d) what an owner does when "not sure" is the answer to
    every command: the typed "no" end to end at a real terminal, with the owner's key; (e) a real practice walk of the
    release step in `docs/PRACTICE.md`, with set-up's whole interview and the settings pull request; (f) a program that
    writes the git folder, against the local read; (g) GitHub's own reading of a UTF-16 workflow; (h) that the call
    table (`freshcall`) has no caller in the field yet beyond the look; (i) blob-less and shallow clones, read offline,
    where the list or the search of the files fails and a typed answer must not stand; (j) a project whose checkout is
    not on the origin's default branch while the tracking refs are missing; (k) a typed answer attempted while the
    origin is unreachable; (l) a brand-new project with an empty origin, walked once for real. If wrong, you would see an owner who is asked
    the deploy question on every command, a scan that waits on the network, or a sign that is not found.
85. **Both real tools, from the owner's one sentence, in an empty folder, on each kind of computer.** The step is marked
    "Partly" until each of Claude Code and Codex has been given the owner's one sentence in a new empty folder and
    followed the page's seven steps. It is proven when each took the owner, the repository and the commit out of the
    address exactly, and nothing else; when what each tool's own sandbox allowed for the clone, and what it asked the
    owner, is written down (and the page's words for it hold); when each tool's real status output (a key kept in the
    keychain, a key in a variable, no network) was read by `factory precheck` into the problem sentences that fit it and
    no other; when the real counts of instruction files, hook commands and allow rules a real tool loads are compared
    with the count the kit makes of the same folder; when the Windows sentence was shown on a real Windows computer; and
    when the page's check printed "same" on a fresh clone on a Mac, on Linux and in Windows' Linux layer (line endings,
    disks that fold case, file modes), with the time the demo then took on each. Check each of these on the real computers. If wrong, you would see a fresh clone
    the check refuses for a difference that is no tampering, a count that is not what the tool loads, or a problem
    sentence that names the wrong cause.

86. **What the real tools load, show and keep when an agent runs from a work area of its own.** Check, with each model
    tool in a work area made by the kit and again with a per-run `HOME` on a Mac:
    (a) which project files each tool loads by itself from the work area, and whether either tool searches the parent
    folders for instruction files;
    (b) what each tool's own status command shows of the account it is signed in as, since the kit reads a sign-in file
    only for a name and never runs that command;
    (c) whether each tool writes its sessions into the folder its variable names, so that the owner's own list of past
    sessions stays clean;
    (d) how a Mac tool behaves with a `HOME` of its own for each run (its sign-in, its keychain, its refresh);
    (e) what a real project's old way of working looks like, against the thresholds the kit uses to choose between a
    new home and staying in place, tuned on the first real projects;
    (f) the real time of set-up for an owner with one account and with all the accounts, with the time and the model
    runs of a first wave.
    If wrong, you would see a project file loaded that the kit meant to leave out, a session of an agent in the owner's
    own list, a tool that asks to sign in again in the middle of a run, a call that sends a project to a new home
    when staying in place would do, or a first day that takes several times what the pages say.
87. **Credentials: what only a real account shows.** Check, with real accounts and real tools:
    (a) GitHub's real words
    for each failure that doctor words on its own: a key that single sign-on has not authorised and one an
    organisation has not approved (the wording of each, and whether the single sign-on header reaches the text the kit
    reads), a key the organisation forbids by kind, an expired key, and the real answer for the rate limit (the refusal
    and the secondary limit); (b) whether a fine-grained key of an administrator's account that can only read passes
    doctor with the line "no write was tried" and then fails at the first write, and what permission GitHub gives for
    it; (c) the real answers of each model tool to the probe of its levels, run in the folder an agent is given; (d)
    where the two tools keep their sign-ins on a Mac (the keychain) against the folders doctor lists and the guard
    refuses; (e) whether the guard sees the real file names of the cloud, cluster, package and container tools (a
    cloud tool's cache of tokens, a package tool's login file); (f) a real export of real transcripts, read for a
    secret in a shape the scan does not know; (g) how many honest projects keep a folder of their own named `.aws`,
    `.kube`, `.azure`, `.fly` or `.bluemix` (the guard closes it to agents by its name). If wrong, you would see a good key called a bad one (or a bad one
    called fine), an agent that reads a sign-in the note lists, or an export that holds a secret.
88. **The analysis of the code, as a real model writes it.** `factory analysis write` has one agent run write each area's
    description and the other family check each paragraph against the lines it quotes. Check, on a real project of a few
    hundred files with both real tools: (a) the share of paragraphs the checker keeps against the ones it drops, and
    whether a dropped paragraph was wrong or only loosely worded; (b) the cost of one full pass and of a refresh after
    one merge, against the bounds `analysis_runs_per_day` and `analysis_paragraphs_per_landing` state; (c) that nothing but advice reads it (a card's grade and the
    merge job are the same with the analysis deleted). If wrong, you would see descriptions that quote lines that do not
    say what they claim, a refresh that costs as much as a first pass, or a verdict that changed with the analysis.
89. **The inbox, spoken to in passing.** The inbox command keeps what the owner says as said, proposes a kind and waits for
    one press. Check, with each real tool in a real chat: (a) how often the chat calls it when the owner says something
    in passing (the call rate for each tool, and what it misses); (b) whether the tool's own approval prompts or sandbox
    let it run the command at all; (c) how often the proposed kind is wrong, and whether one press for each item is
    bearable at ten a day; (d) which account the chat writes the issue as and what the page shows for it, and the time
    from saying to the page showing it. If wrong, you would see an owner's words lost, a prompt the owner must answer
    for every item, or a page that shows an item under an account that is not the owner's.
90. **What each real chat does with the inbox skill.** The two installed copies of the inbox skill are byte for byte the
    same and no test runs a chat. Check, with each model tool, in a project the kit is installed in: (a) say a
    requirement that is not in the plan; read the chat's transcript for one `factory inbox "<your words>"` with your own
    words, a plain sentence that it is kept and nothing changes until you confirm, and no change to the plan or
    settings; afterwards the item is on the next pass's list on the page; (b) confirm it on the page and start a run of
    a card in a new chat of the other tool: its prompt holds the confirmed result as data with nothing pasted by you. If
    wrong, you would see words paraphrased or lost, a plan or setting changed from a remark, or a run that does not
    know what you confirmed.

91. **Set-up's questions and the kit's own line, on real remotes and real downloads.** Check:
    (a) a program that opens a pseudo-terminal of its own and types: the kit takes whoever types at a terminal to be the
    owner, so see what each typed answer does when a program types it, and that the page says so;
    (b) the origin's answer about its default branch and the address the owner confirmed, on a real remote (a renamed
    default branch, a remote that asks for a password, one that does not answer);
    (c) the question "is this the right repository?" on a real GitHub address, an address with a different spelling of
    the same repository, and an address that is not GitHub's;
    (d) the first commit of an empty repository, made by set-up on a real account;
    (e) `factory fresh uninstall` against a real GitHub: the page issue, the labels, the protection and the two refs are
    found or not found as the list says;
    (f) the line `factory doctor` prints about the kit, compared with the line in a release's notes on another
    computer: a download of the release with no git folder, and a checkout whose line endings were converted, must give
    the checksum of the release;
    (g) a project that keeps large files in large-file storage: what the look, the copy and the checks do with them.
    If wrong, you would see an owner's answer taken from a program, a confirmed address that is not the one pushed to, a
    first commit that fails on an empty repository, a list that names what GitHub does not hold, a checksum that
    differs on an honest copy, or a large file copied as its pointer.

92. **Two tiny waves, each counted on its own.** The run is two tiny waves on the practice repository, a trivial task each,
    so that the report can be told the waves apart. Check, once the second wave has landed: `factory report --wave 1`
    names only the first wave's cards and `factory report --wave 2` only the second wave's. If wrong, you would see a card of one wave under
    the other, or a card under no wave.
93. **Run records name the card.** Check that the records of a real run name each agent by its role and its card
    (`builder#12`, `reviewer#12`), and that `factory report --wave 1` shows this wave's runs by role, with the runs of
    the second wave's cards not in it. If wrong, you would see every run under one wave, the same minutes in both waves, or
    "not measured: no run minutes were recorded".
94. **The `Factory use` lines, from the real tools.** Check that each finished run that wrote a log leaves one comment on its card of the form
    `Factory use: <family> <tokens> tokens <minutes> min`, and that the tokens are the count the real tool printed. If
    wrong, you would see a finished run with a log and no such comment, no tokens on a card whose tool printed a count, or the
    report saying "tokens not reported" for a tool that does report them.
95. **A measure that reads a number.** The second wave's file must carry `limits` (the whole numbers `new_files` and
    `new_packages`) and a `measure` (a `name`, the `command` that prints a number, for example the count of the
    repository's tests, and a `target`), or the plan check refuses it with 'the wave has no "limits" …' or 'the wave has
    no "measure" …'. Check, with both in the second wave's file: `factory report --wave 2` shows the number before the
    wave's first landing and the number now, and the verdict (met, missed or unknown). If wrong, you would see that
    refusal on a file that carries both, "not measured:" with a reason in place of a number, the same number before and
    after a wave that added tests, or "met" for a number that did not reach its target.
96. **The owner's minutes and the recovery effort, noted by hand.** The kit counts the agents' minutes, not yours. Check by
    writing down, for each wave, the minutes you spent yourself and each step where you had to recover something, and send
    them with the report. If wrong, you would see a report whose minutes are all the cost you can name, with none of your own
    hour in them.
97. **A tool that reads its prompt from a file, in the box.** Added with a runtime whose `prompt` is `file`. Check, in
    real mode with a runtime of that kind declared, that the box starts and the tool reads its prompt: the run folder's
    prompt file is mounted read only at `/tmp/prompt.txt`, which sits on the box's `/tmp` (a memory file system), so the
    file must show over it. If wrong, you would see the tool say that `/tmp/prompt.txt` is not found, or an empty
    prompt, because the mount was hidden by the `/tmp` that is mounted over it.
