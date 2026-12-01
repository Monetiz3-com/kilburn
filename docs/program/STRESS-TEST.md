# Stress test of the agreed process, 25 Nov 2026

This is a record of 25 November 2026: six hostile readers' attack on the process the owner agreed, and what each attack changed. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Six hostile readers attacked the process in the [Master PRD](PRD.md): the owner of a new project, the adopter of a
half-built project, the owner of every piece of state, a tester of loops and error paths, an infrastructure
engineer, and a tester of bugs, changes and urgent work. This page keeps what they broke and the fix chosen for
each. Line references were to `scripts/sfk/` at main `6f10ea5`, since changed: the code has moved and the line
numbers are dropped below. Prices and plan limits marked "from memory" were not checked.

How to read this page. Each finding keeps the words of the reader who found it, as a record. A mark at its end says
what the code on the head does now: "Closed by" names a task of the build waves ([wave 2](BUILD-W2.md) to
[wave 16](BUILD-W16.md)), "Not closed" says why and points to the README's list of what only a real run can show,
"Superseded" says what replaced it, and "Not verified" means no code or test was found. Where the old words are now
untrue, the mark says so.

## The five questions the owner asked

### 1. How is the status page made, and where does the owner approve?

- **One writer.** A script on the always-on machine recomputes the whole page on every pass from GitHub and main,
  with the same `decide` function the loop uses, and writes only when the result changed. Today three pieces of
  code write or compute it in three ways (`healthpost`, and two unmerged branches). Closed by T4/wave 2 and
  T16/wave 5: `factory page` computes every card with the loop's own `decide`, writes `page.json` and one
  `index.html` only when the bytes change, and `health --post` writes that same page; `healthpost` no longer exists.
- **The page says how fresh it is:** the main version it read, and when the machine and the owner's computer last
  ran, taken from GitHub's own times. Closed by H6/wave 11 and S-P20/wave 13: the page says when the machine and the
  runner last ran, and "nothing has been checked since" is the first item once either is older than two intervals,
  even when no card exists. The page's line for the main version it read is checked by H9/wave 16.
- **A GitHub issue cannot hold a working button.** The approve action is:

| Approval | What the owner does | Why this one |
|---|---|---|
| Project plan, wave, plan change, lesson, risky spec, risky landing | Opens the link and taps Approve on the pull request in the GitHub app | GitHub records the exact version and the account; nobody else can alter it |
| Plain landings as a batch; releasing a held card; the ladder's choice | Replies one word to a numbered list the machine posted (`/approve B17`) | Counts only from the owner's account, unedited, while every listed version is unchanged |
| Production | Approves a release pull request the machine opens at the staging-verified version | The same record as any other approval; the machine deploys, verifies, then moves `prod` |

Superseded by T17 to T19/wave 5, H3 and H7/wave 11 and S-P1/wave 13. The table is kept as the reader's finding. Today
every owner decision is a record for one exact version of one item. The owner makes it on the page's buttons (the
approval function of T18 checks and signs it, H7) or, in practice mode, with `approve-local` on the owner's own
computer, where the record is marked "local, not signed". Set-up always writes `approval_source: records`, so no
`/approve B17` reply, no tap on Approve in the GitHub app and no GitHub review by an owner counts. Plain cleared
cards are approved together with one press (S-P8/wave 13). Production is a promote record made on the page for a
version verified in staging (T23/wave 6), not a release pull request.
- **An approval counts only on a version the machine has marked ready.** Otherwise a builder's push between the
  page and the tap gets an untested version approved. Closed by T18/wave 5 and T8/wave 3: the function writes a
  record only for an item listed as waiting in the current page at exactly that version, and a new commit voids the
  approval.
- **The owner's account must be one no agent uses.** If the review agent signs in as the owner, every agent
  review is an owner approval. `doctor` must refuse an overlap between `owners` and `accounts`. This replaces the
  earlier line "in the plan chat under the reviewer login": the chat hands the owner the link and never approves.
  Closed by T8/wave 3 (amended in wave 9), T26/wave 7 and A4/wave 12: `doctor` and the config check refuse an owner
  name that is an agent's account, set-up refuses it and asks for another name, and the merge job and the record
  reader refuse an approval whose author is an agent login. By records an owner is a name they approve under, not a
  GitHub login (wave 14 ruling).

### 2. Who keeps the Master PRD, README, task tracker and live status up to date?

| Thing | Single writer | From what | Lives in |
|---|---|---|---|
| Status page, both sections | Machine script | GitHub and main, each pass | One issue per wave |
| Task table, progress, attempt counts | Machine script | Task files and `Task:` lines on main | The page, and a generated file off main |
| Daily note to the owner | Machine script | The page; sent once a day only if something changed or waits | A comment the owner gets by email |
| Cards | Machine script | The approved wave file on main | One issue per task |
| Master PRD prose, decisions log, README prose | Primary side, by pull request the owner approves | The plan chat | main |
| Order of work | Primary side, in the wave file | The approved wave | main |
| Lessons, settings | Pull request the owner approves | Step 13; step 0 | main; every reader reads main |
| Must-keep-working set | Step 0, as task files with a proving command | What passes on main at adoption | main |

Marks for the table, row by row.

- Status page. Superseded by T16/wave 5: there is one page for the project, written as a file (`page.json` and
  `index.html`) and posted to one page issue named by `page_issue`, not one issue per wave. The writer is the machine
  pass, or the runner's pass when checks run on the owner's computer (H6/wave 11).
- Task table. Closed by T4/wave 2: progress counts `Task:` lines on main, and `factory prd-table` prints the table
  from main on demand.
- Daily note. Closed by T20/wave 5: `factory summary` writes at most twenty plain lines once a day and hands them to
  `summary_cmd`, a command from the settings. No mail service is built in, so "a comment the owner gets by email"
  depends on that command (README real-run list covers the cloud side).
- Cards. Closed by T9/wave 3: `factory queue` opens one card per task from the approved wave file on main.
- Master PRD, README and order of work. Closed by T12/wave 4: a plan change is a pull request of its own kind that
  the owner approves for its exact version; the queue reads a wave file only from main.
- Lessons and settings. Closed by T30/wave 7 and T12/wave 4 (the lessons kind): a lesson is a pull request the owner
  approves, and settings that judge are read from main.
- Must-keep-working set. Superseded: it is not task files. `factory adopt` runs the setting `must_keep_cmd` on main
  and records the passing tests in the as-is facts (T13/wave 4); whether the gate keeps them passing is Not verified.
- **Generated tables do not live in prose files on main.** Rewriting the PRD table at each landing moves main
  again, forces every open change to be re-tested, and can void approvals. The PRD links to the page instead. The
  goal "zero merges behind" becomes "the page names the main version it was computed from". Closed by T4/wave 2 and
  T33/wave 8: the PRD's "Built today" column and `docs/FLOW.md` are written by `flow-table --write` from the tests
  that passed and checked by `--check`; nothing else generated is kept in a prose file on main.
- **Done means on main with its `Task:` line.** No label and no hand-closed card can mark a task done; closing a
  card stops it. Closed by T4/wave 2 and H12/wave 11: done is counted only from `Task:` lines on main, for open and
  closed cards alike, and where a staging command is set a task is done only when staging verified its version
  (before that it reads "landed, not yet shown working").

### 3. What path does an error, a bug or a new requirement take?

Everything that arrives (a remark in chat, a comment, a user report, a failed check, an outside pull request, a hand
edit to main) becomes one item. The primary side sorts it; scripts sort what a machine detects. The owner is asked
at most one plain question and never has to name a path.

| Path | Trigger | Runs | Owner approves | Bound |
|---|---|---|---|---|
| Change | The owner wants something different from the plan; a proven dead end | 1a for the difference, C, then 1c into the next wave, then 2 to 13 | The change, once | One open change at a time |
| Defect | Landed behaviour does not match its requirement | A reproducing test first, then 2 (short), 7, 8, 9 or 10 by risk, 11, 12 | In the batch | Three attempts, then the ladder |
| Urgent | Production down, data at risk, a security hole, main red | Scripts contain first (roll back, freeze landings, alert); then 7, 8, 10, 12, 12b | Production | Two attempts, then roll back and a person |
| Maintenance | No visible outcome: upgrade, refactor, flaky test, a wrong lesson | 5, 7, 8, 9, 11, 12 against a measurable target | In the batch | One per wave; a main-red fix goes first |
| Small change | Wording or documents only, checked from the diff | 7, 8, 11, 12 | In the batch | One retry, then it becomes a defect or a change |

Closed by T15/wave 4: one table of kinds, steps and bounds in `flow.py`, and a sorter role that sorts each new card
once; a defect with no failing test does not reach the build; a small change that is larger than the size in the
settings or touches a risky path is sorted again as a change. Amended in wave 9 (T14, T15): one change of
requirements is open at a time (a second waits and says for which), an urgent fix may touch only the files its card
names, and maintenance is one card per wave. Changed from the table: an urgent fix has one attempt before a person is
asked (T15), not two. Closed by H11/wave 11: only a card the machine opened itself may take the urgent short path, and
the machine opens one when main is red a second time or a release rolls back. Closed by S-D1/wave 13: set-up switches
sorting on for a new project. "Asked at most one plain question": Not verified.
- **A landed acceptance case is never edited, but it can be retired** by the case that replaces it. Without that,
  a spec mistake, a change from A to B and a removal cannot be fixed. Closed by T14/wave 4: a new case names the
  landed case it retires under `retires` in `task.json`, the grade refuses an edit to a landed case, and the retired
  case stops running.
- **Night-time failure with the owner's computer closed:** the machine alone rolls production back to the last
  verified version under a standing permission given at set-up, freezes landings and alerts the owner. Models
  resume when the computer opens. Closed by T23/wave 6 in part: a failed check after a release rolls the release back
  by itself, only when the release is recent (`rollback_minutes`) and no task in it changes data, and otherwise stops
  and asks the owner on the page. AD32/wave 14 counts a change to a risky data path as a data change. Freezing
  landings is T22/wave 6 (a failed staging pauses them) and alerting is the page and the daily note (S-P3/wave 13).
- **A reverted task leaves the landed set** (a `Reverts:` line), or its proving command keeps main red for ever.
  Closed by T15/wave 4: a landed commit with a `Reverts: <task>` line takes that task out of the landed set and off
  the done list.

### 4. How does the machine get connected?

The owner clicks; nothing secret is typed into a chat and the owner's computer never holds cloud keys.

1. A cloud account signed in as a normal user with two-step sign-in, never as root. A second account for production
   is recommended.
2. A GitHub App for the machine, created from a pre-filled link: it can post results and merge in this one
   repository and cannot change workflows or settings.
3. One pre-filled template launch. It creates the machine (no open ports), a wake function the owner's computer may
   call, an hourly schedule, an idle stop, a hard time limit and a budget alert.
4. Each secret pasted into the cloud secret store through a link, by environment.

Closed by T25/wave 6 and T24/wave 6 for the template and the secrets: `cloud/machine.json` and
`docs/MACHINE.md` create the machine, a wake function, a schedule, an idle exit, a hard time limit (H1/wave 11 added
the idle exit and the spend alert) and a signing key for approvals, and a service's secret is named in the settings
and never typed into a chat. Not closed: no step above has been run in a real account (docs/REAL-RUN.md, items 4 and 12).
The pre-filled link for a GitHub App and the secret-store links: Not verified.

Built in, not left to an agent's memory: change code is tested in a container with no credentials and no network;
deploy rights are used only for code already on main; staging and production have separate roles, accounts where
possible, and separate database projects. A database change is never rolled back automatically, and the owner is
told so in plain words on each release that contains one. A sleeping machine of this size costs roughly $14 to $16
a month (from memory); staging and production hosting cost far more than the machine.

Marks. Closed in part by H3/wave 11 and T22 to T24/wave 6: change code is graded with no token and no model key, and
the merge job stops if it would run code that is not the operator's without the operator's container; staging and
production have separate roles and the release step is given only that environment's secrets; AD32/wave 14 makes a
change to a risky data path a data change, so it is never rolled back by code. Not closed: the fence around
everything the factory owns, separate accounts and separate database projects are not in the template, and "told in
plain words on each release that holds a database change" is Not verified; docs/REAL-RUN.md item 4 covers the cloud
side. The monthly figure stays from memory; docs/REAL-RUN.md item 17 checks it against a bill.

### 5. Can it loop?

Yes, today. Two faults are proven in the code:

- **The failure counter never reaches its limit.** A failed gate bumps it and the stage change in the same pass
  resets it; any new push also resets it (at main `6f10ea5`, since changed). A builder that keeps pushing a
  failing change runs for ever and the owner is never told. Closed by H4/wave 11 and T2/wave 2: the runner posts one
  attempt comment before it starts an agent and the attempts are the sum of its own comments, so editing or
  resetting the state comment changes nothing, and a push or a stage change resets nothing.
- **A parked task cannot be released.** `decide` tests the counter before the stage (at main `6f10ea5`, since
  changed) and the review counters are never reset, so "allow more effort" cannot be carried out without editing
  hidden state by hand. Closed by T3/wave 2 and S-F13/wave 13 (checked again in wave 16): each choice on a parked card is a record the
  page's button writes (T19, wave 9 amendment), `more` adds the attempts set in the settings once per card, and
  `release-card` takes every choice in the one list, `restore` included.

Fifteen cycles were traced. Seven rules make every one finite:

1. One attempts counter per task, computed from GitHub history. A push, a stage change, a re-cut or a revision
   never resets it; only a recorded owner choice adds attempts. Closed by H4/wave 11.
2. The ladder belongs to the original task: one re-cut, which its parts inherit; three attempts each, one by the
   other family, then parked; each "allow more effort" adds exactly three. Closed by T6/wave 3 (the re-cut, once per task) and T3/wave 2 (the other
   family once, then a plain choice), with S-F2/wave 13: one ladder for every cause. Changed: "allow more effort" is
   offered once per card, not repeatedly (T3 ruling, wave 2).
3. A failure that is not the task's fault is never an attempt: a usage limit, a closed computer, main red, a flaky
   test, an expired sign-in, a sleeping machine. Each is a named waiting state on the page with a deadline, after
   which the result reads "not run" and the owner is told once. Closed by T2/wave 2, G5/wave 9, S-F1 and
   S-F3/wave 13, and AD31/wave 14: a wait costs no attempt (a fourth lost connection in a row on one card counts as
   one, a wave 9 ruling), has a deadline (`wait_deadline_minutes`), and shows on the page with its reason.
4. A landing is one commit. A clean merge of main into an approved change keeps its verdicts and the owner's
   approval; the combined result is tested at landing. Without this, five approved changes need fifteen approvals. Closed by S-F10/wave 13: a clean merge of main keeps the
   owner's record, as it keeps reviews. The combined result is tested at landing (T5/wave 2); that a failed combined
   run is split until the failing change is found is Not verified.
5. One open plan change at a time. Closed by T14/wave 4 as amended in wave 9: a second change waits and says for
   which one.
6. A revert removes the task from the landed set. Closed by T15/wave 4 (the `Reverts:` line).
7. A repeated question to the owner is shown once, with its age. Approvals never expire and are never assumed. Closed by S-P10/wave 13 (each waiting item shows how long it has
   waited, and the summary counts everything that waits) and T17/wave 5 (an approval is a record for an exact
   version, never assumed).

The plan chat keeps asking as the owner wanted, but the owner's "ready" always ends it: what is still open becomes
a recorded assumption. The readiness check runs at most twice per version. Not closed: the plan chat is a skill (`skills/flow`), not code,
so these two rules are Not verified in code; `docs/FLOW.md` marks step 1a as partly built and the README's list of
what only a real run can show (item 1) covers what a real model does with it.

## What a new project needs that the design lacked

- The kit ships a tiny runnable skeleton, so the first test has something to drive and the gate can be proven.
  A gate that runs no tests fails. Closed by G1/wave 9 and G6/wave 9: set-up writes a starter (Python or
  TypeScript) from `templates/starter/`, and proves the gate by planting a fault in a scratch copy and refusing a
  test command that still passes; a test file that fails to load is read as not run.
- The first wave is one task: the skeleton, a first test and a way to run it. Waves of five start after it lands. Closed by G8/wave 9: `plan check` refuses a first wave of more than one task on
  a new project.
- The deploy and verify commands are not asked at set-up; a task produces them. Production itself is created by a
  task before the first release. Superseded: set-up asks for the staging, verify and production commands (`-` for
  none), as T22/wave 6 and the wizard have it; whether a task produces them first is Not verified.
- Risk is judged from what a task does until paths exist; an unknown path alone does not make it risky. Not verified: no test was found for it. Risk today comes from
  `risk_paths`, risk labels and the manifest's `risk`.
- The plan approval shows one screen generated from the PRD: what you get, what you do not get, the monthly cost,
  what was assumed for you, what is needed from you and by when.
  Closed in wave 9 (the page's one-screen summary of a plan waiting for approval, T16 amendment) and by the
  `plan-screen` change note: the page shows what you get, what you do not get, the monthly cost, what was assumed for
  you and what is needed from you, computed from the plan pull request's own files at its exact version.
- Set-up needs two accounts at least: one that opens pull requests and one, the owner's, that never does. Superseded by T26/wave 7 and the wave 14 ruling:
  set-up needs two agent accounts (builder and reviewer, which must differ), and the owner needs no GitHub account at
  all: they approve under a name on the page, and an agent account is refused as that name.
- The repository is private by default; documents the owner supplies go in one folder; a secret is entered only
  in a hidden prompt or a browser form. Closed in part by H13/wave 11: `doctor` says whether the repository is public
  or private and what hosted checks cost in each case. Superseded for secrets by T24/wave 6 and AD20/wave 14: set-up
  never asks for a secret, only for its name (capitals, digits and underscores), and the value goes into the cloud
  secret store. A private default and a folder for supplied documents: Not verified.
- A usage limit pauses a card until the limit resets. One builder cap is shared by every project on a computer. Closed by G5/wave 9: a usage-limit wait holds that
  side (no other card there starts) until its deadline and uses no attempt. The builder cap is the per-machine budget
  of memory, processors and disk; its slots are kept in each project's own `.factory` folder, so a cap shared by
  every project on one computer is Not verified.

## What the half-built project needs (the first project, read on 25 Nov)

- **Evidence class in the as-is report.** Four of its nine blocker cases are written to pass while the gap is
  open. "A check that passes on main" does not prove landed there; each item is marked real, scripted, pinned-open
  or none. Closed by T13/wave 4 as amended in wave 9, and A16/wave 12: the as-is facts mark each check's evidence
  class and order the first wave, and `docs/plan/as-is.json` is no longer read as a wave file (AD7/wave 14).
- **Its Master PRD cannot be rewritten in one pull request.** A check in its CI requires the file's present
  structure and exact headings, and the file is edited several times a day. The repair adds the factory's sections
  beside the existing ones and updates that check in the same pull request. Closed by AD6/wave 14 and AD5/wave 14: requirement lines are read
  only inside the factory's own marked section of a document, and pointer lines go only into the status documents
  the owner names at set-up, never into a file the project's check protects. Whether the project's own CI check is
  updated in the same pull request: Not verified.
- **Its own rules must be opened first.** A project's own instruction file may reserve its documents and forbid a
  new queue. The factory may not plan there until the owner records one decision lifting those rules for it. Closed by G4/wave 9 and AD1/wave 14: install and
  set-up write only their own new files and never touch an existing instruction file unless the owner has recorded
  the opening decision, and they undo everything if a check of the project's own turns red.
- **Its gate is long** and needs a database and an identity service. Step 0
  runs it twice on main to learn its time and whether it is flaky, then names a fast subset for each change and
  the full set at landing. Closed in part by T13/wave 4 and AD10, AD21/wave 14: adopt runs the gate twice on main
  with its times and whether the two results agree, starts the test services as the gate does, and names a gate
  that is too slow, whose services did not start or whose command is missing. A fast subset for each change and the
  full set at landing: Not verified. README real-run list item 6 covers the real project.
- **GitHub Actions cannot be switched off first.** Its merge train and its only route to the cloud run there. The
  factory's gate runs beside it in observe mode; Actions goes last, by a pull request the owner approves. Closed by G3/wave 9 and AD33/AD34/wave 14: the cut-over is a
  checklist, checked again before each later step, and it reads the old required checks from the branch protection,
  not from the workflows. Superseded for the kit's own side by the owner's decision against paid Actions minutes: the
  kit uses none, and its own workflows start only by hand (the `fix-actions-off` change note).
- **One lander at a time.** While both processes run, the factory lands through the old train's queue. Superseded by the wave 14 ruling: while
  the old process lands work the factory lands nothing of the project's own, only changes to its own files
  (its settings, plan folder, lessons and marked document section); the hand-over to the old queue is off unless the
  project switches it on. Closed by G3/wave 9 and H5/wave 11: one lander, one lock.
- **Its facts forbid new cloud accounts and paid services without the owner's yes,** and nothing is deployed yet.
  Adoption starts with gate and land only. Closed in part by T13/wave 4: adoption starts in observe mode, where the
  factory's gate reports beside the project's own checks and blocks nothing. The project's facts are its own record:
  Not verified in code.
- **Comment formats must differ.** The old train admits pull requests on a verdict comment from the shared
  reviewer account; a factory comment in that format would admit the old process's work. Closed in part by T13/wave 4 as amended in wave 9 and AD28/wave 14: the
  factory acts only on a pull request it recorded opening and posts nothing on one it did not create. That its
  comment format differs from the old train's: Not verified.
- **A factory card is a child of an existing task id** and carries the existing requirement id. No new numbering. Superseded by the wave 14 ruling and AD6/wave 14: the kit's task ids stay card numbers and the
  project's own ids (`id_pattern`, T13 amendment in wave 9) are shown beside them on the page, the summary and the
  reports.
- **Retiring the old process is a list,** approved line by line, and nothing is deleted while CI still uses it. Closed by AD40/wave 14: the page lists what is left of the old process
  (open pull requests, its workflow, labels and settings) and each with what to do. No build may change them
  (the workflow is under `.github`, the label and the pull requests are not files), so they are the owner's to remove.

Order of adoption: the owner's recorded decision; measure the gate; the as-is report; a separate owner account and
comment format; add the factory's sections; the gate in observe mode; a first wave of small, isolated, plain tasks
landed through the old queue; one risky task in the second wave; retire the old process item by item; Actions last. Closed in part by AD18/wave 14: the half-built walk goes from install through set-up, adopt, the plan,
observe mode, the first task and the cut-over to the first task landed by the factory. Superseded in part: the
first tasks do not land through the old queue (wave 14 ruling above). Not closed: only a simulation on a copy has
run it (README real-run list, item 6).

## Decisions this needed from the owner, and the answers (25 Nov)

Answers: (1) two agent accounts, builder for writing and reviewer for reviews, with the owner's approval moved off
GitHub accounts altogether; (2) every approval on the health dashboard, which becomes a real page with working
buttons (see the PRD); (3) the factory takes over the half-built project's PRD, tasks and status; (4) GitHub
Actions is removed, and the factory is built end to end before adoption; (5) yes; (6) the owner's existing cloud
account. The questions as asked:

1. A separate account for agent reviews, or agent reviews as advice posted from the builder account.
2. Approval by tapping Approve in GitHub from the page's link; the chat hands over the link and never approves.
3. For the half-built project: lift its closed-authoring rules for the factory, on record.
4. For the half-built project: keep GitHub Actions until the factory's gate has run beside it.
5. A standing permission for the machine to roll production back by itself.
6. Where the half-built project's machine runs: its existing cloud account, opened by its administrator, or the
   owner's computer for now.

Marks. (1) Closed by T26/wave 7 and T17 to T19/wave 5: two agent accounts that must differ, the owner approves by a
record under a name. (2) Closed by T16/wave 5, T18/wave 5 and S-P1/wave 13: the page has working buttons where the
approval function is set up, and a practice project is told in one sentence to use `approve-local`; question 2 as
asked (tap Approve in GitHub) is superseded by the answer. (3) Closed in part by G4/wave 9: the opening decision is
one file on main; the real decision is the owner's. (4) Superseded: the factory was built before adoption, and the
kit runs no hosted checks. (5) Closed by T23/wave 6 in the narrower form of the second attack (recent release, no
data change). (6) Closed by T25/wave 6 for the owner's own cloud account; the choice for that project is the owner's.

## Second attack and steelman, 25 Nov

After the owner's answers, three more critics worked on the revised design: one walked it again as both kinds of
owner, one made the strongest case against each of the owner's twenty lessons and its fix, and one set the earlier
review paper against the plan.

### The twenty lessons

One fix holds as it stands (state on each card). Sixteen hold with a change. Three do not hold:

- **Done means a passing check on main.** The secondary side writes the spec, the tests and the code, and checks
  both. A passing test proves little when its author also wrote the code. Fix: acceptance checks written by the
  primary side from the requirement and never shown to builders are the default, and each wave plants one known
  fault to see that the checks catch it. Closed by T10/wave 3, G12/wave 9 and H2/wave 11: hidden checks live in a
  folder outside the repository on the machine, a hidden check also present in the repository is refused, and once
  per wave the machine plants one known fault on a scratch copy of main and records whether the checks caught it.
  Judging commands that skip a test or pass by `true` are refused (H2).
- **A principle check on each wave.** A script cannot check "thinnest path", and the role that broke the principle
  still plans. Fix: principles written as countable limits (new files, dependencies and tools per task) and a
  critique by the other family that cites a principle by id. Closed in part by H12/wave 11: a wave file may carry
  limits (new files, new outside packages) and the measure it should move, the plan check requires them once the
  first wave has landed, the gate refuses a change that breaks a limit, and the wave report shows the measure before
  and after. The critique that cites a principle by id: Not verified.
- **Merged and live-proven as separate states.** The factory's own goal needed production on a project that has
  deployed nothing. Fix: the goal is measured through staging, and tasks that are merged but not live are capped. Closed by H12/wave 11: a task is counted done only when staging
  verified its version, and the queue opens nothing while more than `landed_unshown_max` tasks are landed and not
  shown working. Production still counts only once a project has one (README real-run list, items 14 and 15).

Changes to the others: the page shows each done task's evidence class; a ruling outside a review opens its own
one-line decision change; a task that needs an outside service is not done on scripted results alone; every hold
has a deadline; a flaky test counts only once it fails on unchanged main; "allow more effort" is offered once; a
failed combined run is split until the failing change is found; an approval counts only once it is on GitHub; items
waiting on the owner are capped at five and dispatch stops there.

Marks, one by one. Evidence class on the page: Closed by A16/wave 12 for the as-is facts; whether the page shows it
beside each done task is Not verified. A ruling outside a review opens its own decision change: Not verified. A task
that needs an outside service is not done on scripted results alone: Not closed, README real-run list items 1 and 3.
Every hold has a deadline: Closed by G7/wave 9 (`hold_deadline_hours`) and T2/wave 2 (`wait_deadline_minutes`). A
flaky test counts only once it fails on unchanged main: Closed by G9/wave 9 (a failure is checked once before it
counts; fail-then-pass counts no attempt and shows as unstable) and AD31/wave 14 for main. "Allow more effort" is
offered once: Closed by T3/wave 2 (once per card). A failed combined run is split: Not verified. An approval counts
only once it is on GitHub: Superseded by T17 to T19/wave 5 and H7/wave 11: the approval is a signed record the machine
reads on each pass, never a GitHub review. Items waiting on the owner capped at five: Closed by G7/wave 9
(`owner_items_max`, default five; the queue opens nothing more and the page says so; S-P4/wave 13 counts plans,
releases, lessons and choices as well as cards).

Underneath the twenty are a few causes. The person as message carrier is removed between agents but not toward the
owner, who is still the approval path. Done defined by the author is removed only by the hidden checks. Process
growing faster than product is slowed by caps, not removed: only a real run pulls the work. Not closed: README
real-run list item 8 (what the real run does not use) and item 10.

### What the fixes themselves opened

- **The dashboard.** The key that lets the machine post an approval must never touch the owner's computer; it goes
  from GitHub straight into the cloud secret store. Each approval carries a fresh signature from the owner's device
  over the item and its exact version, so anyone can later check a person approved it. Enrolment needs a one-time
  code; two devices are enrolled; the page shows only facts the machine computed, never an agent's wording; the
  daily note is sent by email, because the owner has no GitHub account to be notified through.
  Closed by H7/wave 11 for the key: it is made in the cloud key service, never leaves it, only the approval function
  may sign with it, and the machine holds the public half. Superseded: the signature is made by the function, not by
  the owner's device, and no enrolment by one-time code or second device was built; the function takes the identity
  from the sign-in gateway and checks it against the list of owners (T18/wave 5). Closed by T16/wave 5 and
  S-P11/wave 13: the page shows only what the machine computed, and card text is cleaned and escaped. The daily note
  is Closed by T20/wave 5 as a command the settings name; the mail service is not built. Not closed: README
  real-run list items 4 and 12.
- **Two agent accounts on one computer.** Every agent can read both tokens, so a builder could review its own work.
  Agent reviews are therefore advice. Each token is narrowly scoped, so neither can change settings or merge.
  Closed by H3/wave 11 and A4/wave 12: every agent run gets a home folder of its own with no sign-in in it, landing
  is always by the merge job under its own identity, an agent's review never counts as the owner's, and `doctor`
  reports a token that can do more than its role needs (H13). Not closed: a program an agent writes could still use
  a token it holds (README real-run list items 9 and 11; the practice-mode limit is said in the README).
- **One cloud account.** A deploy role that can create roles can read the factory's own keys. The deploy role is
  fenced from everything tagged as the factory's; the product is built in the container with no credentials, and
  the step that holds credentials runs fixed kit code only. Closed in part by T25/wave 6, T22/wave 6 and T24/wave 6:
  separate staging and production roles, and a release step given only its environment's secrets. Not closed: the
  fence around everything the factory owns is not in the template; README real-run list item 4.
- **Rolling back by itself.** Only within minutes of a release that changed no data. Otherwise it freezes and alerts. Closed by T23/wave 6 (`rollback_minutes`, no data change) and AD32/wave 14.
- **The urgent path.** Only when a machine's signal confirms it, never on a model's reading of a report. Closed by H11/wave 11: the machine opens the urgent card itself, once per
  failure, and a hand-opened card asking for the short path is sorted as any other.
- **Cut-over on the half-built project.** A drain with a written way back, as the PRD now says. Closed by G3/wave 9 and AD34, AD36/wave 14: `cutover` checks each
  step again, and `cutover --back` undoes the checklist and says so on the page.
- **Set-up for a non-technical owner** is about 110 to 130 clicks and 15 decisions as designed. The likely stopping
  points are two-step sign-in for three accounts, the cloud user page and the token permission page. Not closed: the
  counts are the reader's estimate and no newcomer has been timed (README real-run list item 7).

### The review paper against the plan

The paper said the kit was building process before any real task had run, and asked for a freeze, a real smoke run
and one engine. Since then the core has grown from 7,723 to about 11,100 lines, nothing was deleted, and no smoke
run is on record. Superseded in part: the core is now about 20,500 lines in `scripts/sfk/` under the ceiling of
21,000 that the README states and a test holds so that it may only fall (X1/wave 15). Closed by T31/wave 8 and
X2/wave 15: the second engine (the store, its runner and its commands) and then the kit's own merge train, the hosted
grading and landing paths, the workflow templates and the stand-alone merge-job loop were removed. Not closed: no
real run is on record (README real-run list, opening paragraph). Building eight waves before a real run repeats that at a larger scale. The case for the plan is
that the paper reviewed a task runner, and the owner wants the part before it (requirement to tasks), no paid
checks, and approvals a non-technical person can give; those are the product, not machinery.

Both hold if each wave is proven on a real repository before the next. Order proposed (marks follow the list):

1. Finish W1 (attempts, tests that fail by running, authors run checks).
2. One trivial task on a practice repository on the owner's computer, with both model tools, checks run locally.
3. Fix what that run breaks; run it twice from a clean copy.
4. Close the remaining authority holes and default the guard to observe.
5. Delete the second engine.
6. The checks machine with no cloud role, and the dashboard approval, proven on one real task.
7. Five real tasks on the half-built project.
8. The plan chat on one small real requirement, then the rest.

Marks. Not closed: the build went through waves 2 to 16 before step 2, so steps 2, 3, 7 and 8 are still owed
(README real-run list, opening paragraph and items 6 and 10). Step 1 is Closed by T2/wave 2, H4/wave 11 and H2/wave 11
(attempts, tests that fail by running, and judges that judge). Step 4 is Closed in part by H3/wave 11 and the
practice-mode guard; the default of `mode` is practice. Step 5 is Closed by T31/wave 8 and X2/wave 15. Step 6 is
built (T18/wave 5, T25/wave 6, H7/wave 11) and Not closed: it has never run in a real account (docs/REAL-RUN.md item 4).

### Where the factory fits badly

Adapt: a mobile app (simulator or device farm; store release is the owner's), a product with no tests (the first
wave writes them), a product built on a model (pass rates over several runs). Refuse, and say so: a large monorepo
with many teams, regulated work that needs named human reviewers, firmware, and a project not on GitHub.
Not verified: no code or test refuses these cases, and the README states only in general who the kit is for.
