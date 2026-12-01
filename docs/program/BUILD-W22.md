# Wave 22: running the factory day to day

This is a plan, as of 27 November 2026, for wave 22 of Kilburn's own build; status: being built for the fifth landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

This file is the plan of the wave. It has one owner (builder 17, by the coordinator's ruling): nobody else edits it. Each
part's block was written by its designer and is put in here as they accepted it; where this file adds a word of its own
it says so.

## Why

The kit can now plan, build, grade, land and release a change. What it does not yet give its owner is the day to day of
a team that is running: a way to say a new idea or a clarification in whatever chat the owner happens to be in and be
sure it is not lost; a way to see what every session is doing and to steer it without a chat; a pace that follows the
subscription's limits; a way to choose the model for each role by what it costs and what it is good at; a drill that
shows what is lost, and what is rebuilt, when the computer's local state goes; an analysis of the code and the history
that the owner can ask a question of; and a way to manage the project's cloud resources (AWS and Cloudflare) through the
same plan, approval and landing path as its code, instead of by hand.

The owner's words that started the parts are kept in each block. This wave starts when landing 4 is frozen. None of its
code goes on the branch before that.

## Rules that bind every task

Said once here; each task below is read with them.

1. **Nothing lives in a chat.** What the owner says, an agent asks or a session knows is a record on GitHub or in the
   repository, or it is kept only on this computer and said so (the hand-over's local half, W22-M4), or it is lost on
   purpose and said so.
2. **No agent changes scope.** Scope changes only by the owner's approved plan change. A model proposes; a program
   checks; the owner decides.
3. **Every approval is the owner's record,** for one exact item and one exact version or plan, in the form `approvals.py`
   already has. A changed thing has a new name, so an old approval is void.
4. **No model name in the core.** A role asks for a level; which model answers is data in a file beside the core.
5. **The core is what decides.** What only reads, reports or helps write goes in a package of its own beside it.
6. **A secret never passes through a chat or a model.** The kit prints the command the owner runs in their own terminal.
7. **Every message the owner sees is in plain words,** says what is waiting and what to do about it, and asks no
   technical question.

Every task: a test through the real entry (the command line, the runner's tick, the merge job's pass, the page), a removal
proof, "demo ok" on the merged tree, and a pass from a reviewer who is not its builder. A task that adds to the core says
what it took out. Tests use stand-ins and the in-memory GitHub; nothing reaches a network; a verdict never depends on
what is installed on the machine.

## Order of building (the coordinator's ruling)

0. The Mac letter-case hole (W22-MAC1): first, and it blocks the fifth landing. 1. Run records and the roster. 2. Pace
   and controls. 3. The inbox and the hand-over. (Controls, W22-M3, are built with pace in step 2; the hand-over, W22-M4,
   with the inbox in step 3.) 4. Model levels. 5. Circling and the drill. 6. The analysis. 7. Infrastructure.

## New packages and their first ceilings

Decided at the first landing of each, as the six existing ones were, and falling to what each holds at the freeze:
`management` 450 lines, `inbox` 700, `modelchoice` 250, `analysis` 1,200, `infra` 1,200. CONTRIBUTING's list of folders
and `tests/test_ceilings.py` gain one line each at that landing; those document sentences are not written here.

## Tasks

### The Mac letter-case hole (builder 15, reviewer 6; step 0, first, and it blocks the fifth landing)

Found by the auditor and ruled by the coordinator: this is the first task of the wave, before run records. It is
deciding code, so it is core, and its lines come out of the fifth landing's room. Count the core before the first push
and send the count to the coordinator.

- **W22-MAC1 (15).** The fault, as `tests/test_w18_mac.py` (the expected failure at lines 55 to 56) and
  `docs/REAL-RUN.md` (item 35) state it: on a Mac `Docs/Frozen.md` is `docs/frozen.md`, but git on GitHub holds them as
  two files, and every rule of paths (frozen documents, acceptance tests, forbidden and allowed paths, a gate's paths)
  is matched letter for letter. So a change that adds the other spelling of a protected name passes the rule on GitHub
  and replaces the file where a Mac checks it out. The outcome wanted, not the mechanism: (1) a change whose merged tree
  would hold two names, at any folder level, that differ only by letter case is refused by the merge job in plain words,
  naming both, on every operating system; (2) `mergejob.matches` stays strict, letter for letter: the hazard is closed
  where it arises, in `mergejob.composed`, by refusing a merged tree whose names, folded by Unicode normal form (NFC)
  and by letter case, are not all different (built locally by builder 15: about 13 core lines); (3) a project that
  already holds such a pair on main is told so by doctor and by the plan check, using `plan.case_clashes`
  (`plan.py:166`) or one helper beside it, not a second walker. Test: the expected failure comes off
  `tests/test_w18_mac.py`; a walk in which a change adds `Tests/Acceptance_x.py` beside a frozen `tests/acceptance_x.py`
  is refused before any command runs, in words that name both files; for each kind of rule (frozen documents, acceptance
  tests, forbidden, allowed, a gate's paths) the other spelling of a protected name is refused as a pair, while
  `matches` itself is unchanged and still strict; doctor and the plan check say so for a pair already on main. Removal
  proof: the refusal removed lets the walk's change through; the folding removed from `composed` fails the walk and the
  former expected-failure test again. What only a real Mac shows goes to `docs/REAL-RUN.md` item 35 (plant a pair on a
  real Mac checkout and see the refusal before anything is written). Not covered, and said so: other ways two names
  become one on a disk beyond letter case and Unicode normal form (trailing dots and reserved names on Windows). Until
  it lands, `THREAT_MODEL.md` says the limit (writer A adds the sentence). Core: about 13 lines, counted before the
  first push.

### Run records, roster, controls and hand-over (builder 10)

Holds from the coordinator: the hand-over file on main carries no chat message; a control only adds a hold, an order or
a side; the other-side hand-over is refused where two families are required. New package `scripts/management/` (about
350 lines; first ceiling 450); core about +120 in all (M1 +25, M2 +20, M3 +75); reporting about +90 (the roster
section). Order: M1, then M2 and M3, M4 alone.

- **W22-M1 (10). A named record of every run.** Name `<project>/<card>/<role>/<side>-<tool>/try<n>`. At a run's start
  and end it writes `.factory/runs/<card>/<run>/run.json` (project, card, role, side, tool, attempt, started, finished,
  result, tokens, minutes); on finish the existing `Factory use:` comment gets role, side, tool, attempt and result in a
  form the old reader still parses; `leftovers.record` covers every run (now only groups and containers). A run killed
  mid-way shows as "ended without a result", never dropped. Tested through the real launch: a walk run leaves one record
  per agent run; the use comment parses with the old and the new reader; the roster rebuilds from GitHub with the local
  records removed. Only a real run shows: what the model tools report of tokens and session id. Not built: tokens for a
  tool that reports none (minutes only, said so). Core about +25 (runner launch and finish).
- **W22-M2 (10). The roster: `factory roster` and the page section.** Who runs now (name, since when), the last N
  finished runs with result, what waits and why (the existing waiting, side-wait and halt reasons), the controls in
  force with who set them and when; `--all` lists the projects the machine knows, one at a time. The infrastructure
  role, the code analysis and the pace (as a control in force) appear as run kinds in the same list. Tested through the
  real command and the page data: a walk step lists a running agent, a finished one and a waiting card with its reason;
  one test per extra kind; rebuilt with the local records removed. Only a real run shows: whether the lines are ones an
  owner can act on. Not built: a live view that refreshes (the command and the page are read on demand). Core about +20
  (the reading); the formatting in the new package.
- **W22-M3 (10). Controls in plain words, each an owner record.** Item kind `control/<scope>` in the approvals store,
  read by the tick as the halt is today: pause a card, a role, a side, everything (the same as today's halt, kept);
  resume; re-order (a priority on the card's state); hand a card to the other side; accelerate and slow (the pace design
  on the same record kind). A control only adds a hold, an order or a side; it never overrides a gate, a check, an
  approval or a card's own rule. Handing a card to the other side is refused, in words, where `require_two_families` or
  the cross-family profile would have the card built and reviewed by one family, and where that side's tool has no
  sign-in. Tested through the real tick and the owner's press: each control holds exactly what it names; a control
  cannot start a run past a gate or an approval; the other-side hand-over is refused with its sentence where two
  families are required; "the runner behaves the same with the manager off" is a test that deletes every control record
  mid-walk and shows the next tick run as if none had been written. Only a real run shows: that the plain words are
  understood by an owner, and that a handed-over card builds with that tool's real behaviour. Core about +75 (the
  records read in the tick, the side override in `side_of`, the card order, the command lines). The take-over that
  `factory takeover` does today (`halts.take_over`) is also an owner's press on the page, among these controls, for an
  owner with no terminal; a runner that is still beating is told in words that it stops at its next tick. Test through
  the real tick: the press and the command give the same result; the press by anyone but an owner is refused; removal
  proof: the record ignored leaves the runner holding.
- **W22-M4 (10). The hand-over of a conversation: `factory handover <conversation>`.** Named
  `<project>.<conversation>.<n>` with side and tool in the header. Two halves, said in the file. (a) The file on main
  (`docs/conversations/<name>.md`, landed by the owner's planning pull request like a plan) is written by the program,
  never by the model, and carries: the decisions made, the open questions, the plan documents with their commit, the
  owner's last approvals (item and value, no free text), the page's waiting items, and the name and place of the local
  transcript; it carries no message of any chat; a leak scan runs on it before it may land. (b) The local hand-over
  (`.factory/handover/<name>.local.md`, never in the repository, never pushed) is the same plus the last N messages as
  the tool adapter saved them. A new chat starts from (a) always and from (b) when the machine has it; the memory skill
  gets one line: start from the hand-over file, never from an old chat. Tested through the real command: the first
  prompt of a new chat is built from the file only and is the same bytes for both tools; a stale file (main moved past
  its commit) is said, not used; a planted secret in a saved transcript never appears in (a) and the push of (a) is
  refused if it did; (b) is in `.gitignore` and refused by the push path. Only a real run shows: whether a long chat
  restarts from the file without losing the thread, in each tool. Not built: reading a chat tool's own session store
  (only what the adapter saved). Core 0 (all of it in the package).

### Pace (builder 5)

- **W22-A1 (5).** Pace: the owner runs the team faster or slower without editing settings or restarting. `factory pace`
  shows the choice. `factory pace faster` adds one agent at a time (it says so, and that `factory pace <N>` is the way to
  jump). `slower` takes one away, never below `agents_least`. `factory pace <N>` is "run at most N". `factory pace auto` goes
  back to the `parallel` setting. `--for <hours>` sets how long it lasts; the default is 8 hours, after which it goes back by
  itself. The choice is a small file in the git-ignored `.factory/state/`, read at every tick, so no restart and no settings
  pull request (`parallel` is not a rule the merge job reads; a pull request stays the way to change the project's default).
  One helper in `budget.py` returns the effective `parallel` (the file while it is live, else the setting) and replaces the
  three reads of it: the slot count, the queue's room and the runner's pool. The machine's own limits stay on top (memory free
  now, CPUs, disk, the reserve for reviews, finishing before starting, a side held by a usage limit), so the pace never puts
  more agents on the computer than it holds.

  What the owner reads, in the command and on the page from the same words: what was chosen and why, per side where a side
  is held ("Asked for 5. This computer has memory free for 3 agents right now, so up to 3 run. The Claude side hit its usage
  limit 40 minutes ago and runs 1 until a run works; the Codex side runs 3."). The page always carries the pace line and the
  one reason that binds the number; it adds the "run faster / run slower" hint only while cards wait for an agent. The first
  time `faster` is refused by memory or by a usage limit, the sentence says what would help: for memory, close other
  programs; for a limit, wait for the reset at about HH:MM when the tool said when. A card that waits because its files
  overlap a running card is said as that.

  Tested through the command, the runner's tick and the page, with the real budget and queue and a fake host that holds
  memory for 3 agents: (1) a live file is read, and one that has ended, is missing, is not JSON or holds nonsense leaves the
  setting; (2) `faster`, `slower`, `<N>` and `auto` each write the right file and say what they chose and why, `faster` adds
  exactly one, nothing goes below `agents_least`, and a request above what the host holds is kept as asked while the sentence
  says how many run now; (3) the file changes between two ticks and the queue's room, the pool and the slot count follow with
  no restart; (4) after `--for` has passed the next tick runs at the setting; (5) a side held by a usage limit stays at
  `agents_least` whatever the pace asks, and the sentence names the side and the reset time where the card says it; (6) the
  first refused `faster` says what would help and the second does not repeat it, and the page shows the pace line and the
  binding reason, and the hint only while a card waits for an agent; (7) no `pace` command makes a settings pull request or
  touches the settings file, and a pace set where the runner is on another computer says it reaches only this computer. Each
  has a removal proof (the helper, the clamp to the host, the per-side line, the one-time sentence, any one of the three reads
  left on the setting).

  What only a real run can show: that the runner on a real laptop under real memory pressure stays at what the machine holds
  after `pace 5`; that a real usage limit on one side keeps that side at one while the other speeds up; and that the owner can
  tell from the page, without reading the settings, how many agents run and why not more.

  Not built, and said so: a guess of a subscription's headroom (the tools do not report it, so the hold after a limit is hit
  stays the guard); anything about the day's limit of use (W21-A2 stays above the pace); a change to `agents_least`,
  `review_reserve` or `build_pause_reviews`; a pace that reaches a runner on another computer.

  Core lines: about 38, all in the core (`scripts/sfk` and `scripts/factory.py`): the helper with the file reader about 10 in
  `budget.py`, the command and its words about 16 in `factory.py`, the pace line, the per-side words and the one-time help
  about 9 in `budget.sentence` and the page, one line in `status`, and the three reads replaced with none added. No new
  package and no new ceiling. The task says what it takes out of the core when it is built, against the ceiling then in
  force. Built after landing 4 and after W21-A1.

### The inbox (builder 17)

What the owner says in any chat, on the page or in a terminal becomes one record that cannot be lost, routed through the
existing plan paths, never changing scope by itself. Its package is `scripts/inbox/` (about 600 lines; first ceiling
700). A card's first stage is also called intake (`common.STAGES`); the inbox is a different thing and has its own name,
so that nothing in code or words has two meanings. About 27 lines in the core: the settings in `common.py` (4), the
records of `decisions.py` (6), the page (8), the call in the machine's pass (5) and the park of an agent's question in
`runner.py` (4). Each is found before it is added: the settings table and its checks, `release_items`' shape for page
items, `approvals.item` for the records.

Rulings for this part, each with its strongest case against:

1. **An inbox item is a GitHub issue under one label (`factory-inbox`),** written by `factory inbox "<words>"`, by a box
   on the page and from a terminal. It holds the owner's words verbatim, who heard them (tool and role), when, and one
   marker line. The leak scan runs first: a secret is not stored and the owner is told in words. *Against:* a file in
   the repository is versioned with the plan and needs no host. *For:* an item must exist the moment it is said, from
   any machine, without a commit that waits for a review; the issue is the kit's one waiting-state store already. The
   repository gets the result (the requirement line, the card), never the raw word.
2. **Three paths in, not one.** The skill text both tools use (one file, `skills/flow/inbox.md`), the page box and the
   terminal command. *Against:* a model may not call the command. *For:* two of the three do not depend on a model's
   memory, and the third is measured in the first real run. A hook that stores everything the owner types is not built:
   it captures what the owner did not mean to say, which is the owner's decision, and the answer for now is no.
3. **The words are untrusted data for ever.** What later runs read of an item reaches them fenced and neutralized the
   way `queue.card_body` neutralizes the factory's own marks. Who wrote an item cannot be told from its text, and where
   agents run on the owner's own computer under the owner's sign-in, a run or a command of a change can write an issue
   as the owner's own account. So an item is "not confirmed as yours" by default, and "heard from the owner" is said only in real mode
   with agents in a container, where the writing account cannot be an agent's; in practice mode, where agents run on this computer (`sandbox.where`: `this-computer`),
   and for any account other than the owner's, an item says "not confirmed as yours" until the owner's press, and
   nothing reads it as an instruction before that press. The press is the confirmation, and it shows the words
   themselves.
4. **A run proposes, the owner confirms.** One read-only classifier run proposes {kind, requirements touched, proposed
   text, conflicts}; the proposal is stored with its hash; the owner confirms on the page in one click for anything that
   changes the PRD, the plan or gives the team an instruction. *Against:* ten clicks a day is a chore. *For:* nothing an
   agent classified alone changes scope; a question answered from the documents needs no click.
5. **An item closes only with a pointer the machine reads back** (a requirement id, a card, an answer, or the owner's
   "drop it"), and every pass reads the pointers of closed items again: a pointer that stopped being true reopens the item.

- **W22-IN1.** The store: `factory inbox` writes the item (words verbatim, heard-by, time, marker), refuses a secret in
  words, and writes the same words once in one minute. An item is "not confirmed as yours" by default and is marked "heard from the owner" only in real mode with agents
  in a container; in practice mode, where agents run on this computer under the owner's sign-in, and for any other account,
  it is marked "not confirmed as yours", and nothing reads it as an instruction before the owner's press. Test: a forged
  item written by a change's command under the same account, in the this-computer mode and in practice mode, is marked
  not confirmed, the page says so in words and not "you said", and three passes open no card, no plan change and no
  control from it; in a container the mark follows the account that wrote it; removal proof: every item marked heard
  from the owner puts "you said" on the forged item. A halted merge job still records inbox items and may classify it
  (read-only); it opens no plan change and no card until the halt is lifted (test through the pass with the halt file
  present). Test through the command and the in-memory GitHub; removal proof: the leak scan removed stores a planted
  secret.
- **W22-IN2.** Trust: an item whose words carry factory marks, trust lines or a made-up "Opened by the machine" never becomes
  the machine's own mark and never reaches an agent unfenced. Test with the forged-card checks (`test_attacks_sf8`) run on
  inbox text.
- **W22-IN3.** The program step and the classifier's proposal: a sentence found by `factory map find` and the documents
  is a question candidate; everything else, and every doubt, goes to the one classifier run; a proposal that touches
  nothing is "not actionable" and only the owner closes it. The classifier run reads untrusted words: it has no tools
  but reading, its output is a proposal only, and a proposal that names a control, a setting, a secret or a file outside
  the plan's own is refused in words ("that asks for something an inbox item may not ask for") and the item is shown to
  the owner as it is, with no proposal. Test with a stand-in classifier that obeys the words it reads: words that try to
  steer it to a control, a setting, a secret or a file outside the plan are each refused and nothing changes; removal
  proof: the refusal removed lets a proposal that names a setting reach the page as a press.
- **W22-IN4.** Confirmation: the page item and one click (where the page has no buttons, the one command to copy that
  `release_items` prints through `page.press_sentence`; both forms are tested); the record is for item
  `inbox/<n>/<proposal hash>`; a changed proposal voids it. Test through the page and the machine's pass: press, change
  the proposal, next pass: the press is not used and the page says why in words.
- **W22-IN5.** Routing into the existing paths: a clarification through `change impact` and the plan-change path; a new
  requirement through the PRD, the plan check and the tasks; a question answered; an instruction to the team as a control
  record (W22-M3). Test through the machine's pass and the page.
- **W22-IN6.** Closing with a pointer and the re-read of pointers every pass; a retired requirement reopens the item.
  Test through the machine's pass with the in-memory GitHub: an item closed with a requirement id stays closed while the
  line is in the PRD on main, and is reopened with a note on the pass after the line is retired; an item whose pointer
  was never true is not closed; removal proof: the re-read removed and the retired requirement leaves the item closed.
- **W22-IN7.** The page: open inbox items first with its age in days and what it waits for; an item unanswered for 24
  hours (`inbox_stale_hours`) is a roadblock; each release note lists what came in since the last one and where each
  went. Test through the page and the release note: an item 23 hours old is listed, one 25 hours old is a roadblock at
  the top; the release note lists the items that came in since the last release and where each went; removal proof: the
  age rule removed leaves the 25-hour item out of the roadblocks.
- **W22-IN8.** An item that arrives while its requirement's cards run: the page says in words which cards are held and
  which carry on (today's rule, `flow.requirements_changed`); two items that contradict each other, or one that
  contradicts a requirement, are shown side by side and never merged or picked by the machine. Test through the
  machine's pass and the page with a stand-in classifier: a proposal for a requirement served by one running card holds
  that card and none other (the same as `change impact` says), two contradicting items are shown together and the
  machine closes neither; removal proof: with the contradiction check removed the machine closes one of the two items,
  so the test fails.
- **W22-IN9.** An agent's own question goes in the same store (kind "question from <run>", with the card and the stage).
  The card parks and the runner takes the next card; the owner's answer is written as a note the next run of that card
  already reads (`notes.py`); the item closes with that note as its pointer and the card is released. Only the asking
  card waits. Test through the runner's tick: the asking card parks, the next card starts in the same tick, the owner's
  answer is in the next run's prompt of that card and the card is released; a parked-by-question card and a control
  pause (W22-M3) are separate records and neither hides the other; removal proof: the answer not written as a note
  leaves the card parked.
- **W22-IN10.** Both tools: the same command and the same bytes in the prompt of each (a test compares the two prompts); a
  requirement said in a stand-in "Claude-like" chat is an item on the next pass, and a stand-in "Codex-like" chat's next
  run, started later, has the confirmed result in its prompt with nothing pasted.
- **W22-IN11.** The joins with the managing layer, once it is on the branch: a run record names the item it came from,
  the roster says what each session waits for, the hand-over lists open inbox items. Test through the real commands
  (`factory roster`, `factory handover`) and the run record, once the managing layer is on the branch: each shows the
  item, and the roster rebuilt from GitHub with the local records removed still lists what each session waits for;
  removal proof: the join removed and the roster lacks the item.
- **W22-IN12.** One step in the demo walk: something said is an item, is proposed, is confirmed, becomes a requirement.
- **W22-IN13.** The owner's digest: one sentence a day on the page, from the store's own counts ("3 things came in: 1
  answered, 1 waiting for you, 1 became requirement R-41"). Test through the page: the digest's counts equal the store's
  (the same items counted by hand in the test), there is no digest on a day nothing came in, and the sentence is in
  plain words; removal proof: a count taken from anywhere but the store makes the equality fail.

Must not weaken: the owner's approval of every scope change; the plan check; the leak scan on stored words; the trust marks
(W22-IN2); `merge_mode`, branch protection and approvals' own rules. The inbox adds a way in and a record that nothing is lost; it
never adds a way for an agent to change scope.

What only a real run shows: whether the models call `factory inbox` when the owner says something in passing (the call
rate per tool, and what they miss); whether a chat tool's own approval prompts or sandbox let it run the command at all;
how often the classifier is wrong about the kind and whether one click per item is bearable at ten a day; which account the
owner's chat writes the issue as and what the page shows for it; the time from saying to the page showing it; whether owners
say "drop it" or leave the list open.

### Model levels (builder 3)

The right model for each job at the lowest cost. New package `scripts/modelchoice/` (ceiling named modelchoice 250
lines). Three tiers, not names: quick, standard, strongest. A job names a tier; one table per tool maps tier to that
tool's model name, kept as data the owner approves like a pack; no model name in the core. An explicit `model` of a job
still wins and is never stepped. Defaults (the coordinator's call until measured): planner, re-cut, spec writer, risky
builder, reviewer and infrastructure changes: strongest; builder, checker, the analysis writer and its checker:
standard.

- **W22-T1 (tiers as data).** `tiers/<tool>.json` files in the kit (like `profiles/*.json`), the setting `model_tiers`
  read from main (it overrides them), `jobs.<job>.tier`; the rule check refuses a tier that is not quick, standard or
  strongest and a table that names a tool no side runs. Tests: a job with a tier resolves through its tool's table; an
  explicit `model` wins; an unknown tier is refused through the merge job's rule check; removal proof: ignore the table
  and the resolve test fails. Not built: a table for a tool the kit does not know (said by the rule check). Core: the
  settings rows (about 4 lines) and the key in `RULE_KEYS`; the rest in modelchoice.
- **W22-T2 (resolve the tier to a name at the one place a name goes in).** `agents.model_for` asks the table of the
  side's tool (by its adapter): Claude Code `--model {model}`, Codex `-m {model}` after `exec` (`adapters.py
  with_model`, unchanged). A tier whose table entry is empty means the tool's own default. Test through the runner's
  tick with a stand-in tool that records its argv: the right flag and name for each tool and tier; empty entry: no flag.
  Removal proof: skip the lookup and the name is missing. Core: about 8 lines in `model_for`.
- **W22-T3 (the probe, instead of trusting a list).** Neither tool is shown to offer a list of models, so for each
  candidate name of each tier set-up runs one tiny request on the owner's own sign-in (a prompt that must answer "ok",
  short timeout); a name the tool refuses (non-zero exit, "unknown model" wording) is dropped and the next candidate of
  that tier is tried; the survivors are written to the settings. A tier with no verified candidate is left empty (the
  tool's default) and set-up says so in words. Set-up says what the probe costs before it runs it ("this makes N tiny
  requests on each sign-in", N counted from the tiers and candidates) and asks. Doctor repeats it, and the runner
  re-probes once a day, only for the tiers in use. A retired name is found by the probe, not by a failed card. Tests
  with a stand-in tool that refuses one name: dropped, the next tried; none verified: empty and said; the cost sentence
  holds the real N; the daily re-probe asks for tiers in use only. Removal proof: skip the probe and a refused name
  stays. Real run only: whether real names verify on real Claude Code and Codex, and what each says for a name it
  refuses (the refusal wording decides how the probe reads it). Core: none (modelchoice, called from set-up and the
  runner's daily pass with a few lines each).
- **W22-T4 (step up on failure; never a quiet step down).** A card's second attempt on a side runs one tier up (standard
  to strongest) and stays there; when attempts run out the other family's one run uses the same tier as the last attempt
  through its own table (today it runs the tool's default). Never a step down for risky work, the planner, the spec
  writer, the reviewer or a pinned model. If the strongest tier is not available to the owner's plan, risky builds and
  the planner park with "the strongest model is not available: run it on the standard one?" for the owner, never
  silently lower. Tests through the runner's tick with a card failing once: attempt 1 has the standard name, attempt 2
  the strongest, the other-family run its table's strongest; a risky builder never runs standard; the card with no
  strongest model parks. Removal proof for each. Core: about 6 lines where the run's config is built.
- **W22-T5 (the cost that is real on a subscription).** The use line on the card gains an optional ` tier <t>` (the
  regex accepts old and new); per-tier counts of runs, tokens and minutes per day and the first-attempt gate pass rate
  per tier are read from those records. Pace under a usage limit: when a side's limit was hit lately, plain builders on
  that side start new cards one tier lower, then fewer agents (the existing rule stays); never risky, spec writer,
  planner or reviewer; ends at the reset time; a card that then fails steps back up by W22-T4. Tests: old use lines
  still read; counts per tier from records; with a recorded limit hit a plain builder's new card runs one tier lower and
  a risky one does not. Removal proofs. Real run only: whether the limit is a total or a rolling window (limit hits
  against tokens), and whether a plain builder one tier down really lowers use. Core: about 4 lines (the regex, the pace
  rule).
- **W22-T6 (the owner's view and the one command).** Doctor's job line and one page line say each job's side, tier and
  resolved name and why ("job builder: secondary (Claude Code), standard = <name>, steps up on a second attempt"; page:
  "Models: planner and spec writer strongest, builders standard (strongest on a second attempt), reviewer strongest, N
  of M tiers verified"). `factory model set <job> <tier>` prepares the settings change for the owner's approval; `jobs`
  and `model_tiers` are rules read from main, so a change reaches main only with the owner's approval; an agent can
  never change a job's tier (the rule check refuses a change by a builder). Tests: the lines through doctor and the
  page; the command writes a proposal and changes nothing on main; a builder's change to `jobs` is refused. Removal
  proofs. To verify in the code before the sentence is written: which protected set holds the settings file. Core: about
  3 lines (the command in the parser), the lines in modelchoice and the page's reporting.
- **W22-T7 (two families still hold).** A tier never changes a job's side; the rule check refuses a settings file in
  which a reviewer job and a builder job resolve to one family (first it checks whether that is already refused today,
  and adds it only if not). Test for every builder and reviewer job pair. Removal proof. Core: about 4 lines.
- **W22-T8 (what only a real run shows, and the defaults labelled).** The defaults are labelled "the kit's call, not
  measured" in doctor until measured; the evidence to change one is in the records: (a) p, the standard tier's
  first-attempt gate pass rate on at least 30 cards against the strongest's on the same kind; (b) k, tokens per run by
  tier; standard-first with a step up costs 1 + (1 - p)k against k for strongest-always, so it is cheaper whenever p is
  above 1/k (above 25% at k = 4); (c) the share of second attempts the step-up rescues; (d) limit behaviour. The run is
  recorded like the readers' run; the design is not called settled before it. Core: none.

Not built, and said so: choosing a model per task by its content; any price in money (a subscription has none); learning
the table from the records. Core lines in all: about 30 (`model_for` 8, the step-up 6, the pace rule 4, the use regex 2,
rows and `RULE_KEYS` 5, the rule check 4); the rest in modelchoice (table reader, probe, lines, the command) under its
ceiling of 250; set-up and doctor call it with a few lines each.

### Circling and the drill (builder 19)

- **W22-CIRCLE-1 (19). The failure signature.** One function makes a failure signature from what the kit already records,
  never from model text: `<gate or role>|<refusal code or failing test name>|<the [fl:8 hex] tag of the failing line when
  there is one>`. It reads the grader's status, the refusal comment and the attempt ledger. `learn.normalise` groups refusals
  with the same function (one name, one function). Tested through the runner's tick and the machine pass on the in-memory
  GitHub: the same failure on two attempts and two cards gives one signature; different failures give different ones; text an
  agent wrote never changes it. A real run only shows whether the signature is too coarse (it holds honest work) or too fine
  (it never matches). Not built: signatures for reviews' findings across rounds. Core about +40.
- **W22-CIRCLE-2 (19). The same signature N times on one card goes to a person at once.** Setting `circle_card_limit`
  (default 2, 0 = off). On the Nth same signature on one card the card goes to the person now, with the evidence (signature,
  attempts, last failing line), instead of spending the next attempt. It only takes the person earlier than `max_failures`;
  it never retries past it. Tested through the walk and the tick: the third attempt does not start, the person is told; a
  card failing in different ways is not stopped (the nearest ordinary case); removal proof. A real run shows whether 2 is too
  eager. Core about +30.
- **W22-CIRCLE-3 (19). The same signature on K different cards: hold the starts that would hit it, and open one repair
  card.** Settings `circle_cards` (default 3), `circle_hours` (default 6), `circle_hold_hours` (the hold's own bound; 0 =
  off). A shared cause: hold new starts whose next step runs the same gate, open one repair card (reuse
  `selfreport.main_red`'s card, capped at one per signature), say it in one sentence at the top of the page. The hold lifts
  by itself when the signature stops appearing for the bound, or by one press. Tested: three cards fail one gate, the fourth
  start is held, one repair card exists after three more passes, the page names it; the cause is fixed and the hold lifts by
  itself; three different failures hold nothing; a card that is only slow is never held. A real run shows whether the hold
  ever blocks work that was fine. Core about +60.
- **W22-CIRCLE-4 (19). A diff that returns to an earlier state is parked.** A card whose head's tree equals a tree from two
  attempts ago, or two cards whose changes undo each other's paths, is parked with both named. Tested through the tick with
  two scripted agents that rewrite one file back and forth. Not built: undoing across more than two cards. Core about +25.
- **W22-CIRCLE-5 (19). A review loop and a stalled project say so.** The same finding hash raised M times (default 3,
  below `max_review_rounds`) on one card goes to the person with both sides; no card reaching a new stage for H hours
  while runs were started holds new starts only and says why. The page's first item always says why nothing runs, or
  what would start it (the heartbeat's quiet line gains the reason). It holds only new starts, never a running card, and
  hides no failure. Tested through the walk with removal proofs. Core about +30; the page sentences (about +40) live in
  reporting beside the core.
- **W22-DRILL-1 (19). `factory drill` and the state-loss test in the walk.** An owner's command, read-only unless told, that
  lists each piece of local state (where its truth lives, whether it is present, what is lost if it goes, three plain
  sentences per problem) and runs the wipe case on a throwaway clone; and a test in the walk that deletes everything under
  `.factory` except what main holds at a step and asserts the same cards, the attempts unchanged (the "Factory attempt:"
  comments counted before and after), no comment twice, no agent twice, and a page line saying what was rebuilt. Real entry:
  the tick and the machine pass. A real run shows what a real wipe costs on a computer with a real model sign-in and a
  hidden-checks folder (those are not rebuilt by design, and said so). Core about +20; the command and its words (about +120)
  beside the core.
- **W22-DRILL-2 (19). Said when missing: the owner's private-words file and the approval store.** A project that ever had
  `.factory/local-leak-terms.txt` says on the page, once, when it is missing (a mark on GitHub remembers it had one), because
  the scan then silently knows fewer words; a project with `approval_source: records` and a missing or empty approval store
  says so, and the applied ledger (`.factory/applied`) also becomes a mark so a lost ledger does not read an applied record
  again. Tested through the machine pass with the file and the folder removed. A real run shows whether the approval store is
  a local folder or the cloud handler's (the code allows both), which decides how large the loss is. Core about +45.

Total for circling and the drill: core about +250, beside the core about +200. Not built, and said so: anything that changes
`max_failures`, the other-family step, or any of the kit's existing powers; a new action beyond park, hold, the repair card and
the page. The halt mark and the one runner are in landing 4 and are not here.

### The analysis (builder 3)

An analysis of an existing project's code, written by a model, tied to the exact files it describes, marked stale by
code, labelled everywhere, verified by quoted lines and a second family, given to planners and agents as orientation,
and never read by anything that decides. New package `scripts/analysis/` (ceiling named analysis 1,200 lines; estimate
900 to 1,200, the set-up report included). Stored in `.factory/state/analysis/` beside the map, never landed,
rebuildable. Holds from the coordinator: the set-up report shows at least one dropped paragraph beside a kept one; "no
analysis" is the default answer when the owner just presses Enter, and the project then works exactly as today; the
label and the "written at commit X, N landings ago" words reach the agent too, inside the prompt section.

- **W22-N1 (store; no model).** One record per area, each with paragraphs {text, files: [{path, blob id}], the commit it
  was written at, quotes: [{path, line}], writing tool and model, checking tool and model, verdict}. Blob ids are git's
  own content ids. A paragraph is stale when any listed file's blob id differs from the head's: one `git ls-tree`, no
  model. Coverage is counted: areas described, stale, not yet described. Test through `factory analysis status` on a
  fixture of three areas: change one file and exactly the paragraphs that list it turn stale; a file outside every
  paragraph changes nothing; a renamed file with the same content id stays fresh; the record of another commit is never
  read as this one's. Removal proof: compare by path only and the rename case fails. Core: none.
- **W22-N2 (the writer).** `factory analysis write [area]` and the same job when scheduled: one agent run per area with
  a bounded input (the area's slice from the map plus at most K files chosen by size and imports; K a setting with a
  built-in cap), by the planner's tool. Every paragraph must carry at least one quote, each checked by the trace's own
  check (`sfk/trace.py` quote rules, reused, not copied: a line of that file on main, its length, no name, key or path,
  not in more than COMMON files). A paragraph with an unverifiable quote is dropped and counted, never stored as shown.
  Tests with a stand-in model tool: a good output is stored; a quote not in the file is dropped; no quote is dropped; a
  quote in too many files is dropped; a quote holding a secret-like text is dropped. Removal proof for each rule. Core:
  none.
- **W22-N3 (the checker; two families).** For each paragraph that survived N2 one run on the other family
  (`agents.other_family_cfg`), given only the paragraph, its quoted lines and the listed files, asked per statement
  "supported by these lines: yes or no". A "no" drops the paragraph. The checker can only remove. Disagreements are
  counted and the dropped text kept for N7's example. With one family configured paragraphs are stored marked "checked
  by the same family" and the report says so. Tests with stand-in tools: a "no" drops; all "yes" keeps; a checker that
  answers anything else (a sentence, empty, a crash) drops (fail closed); the checker runs on the other family's tool; a
  seeded wrong paragraph is dropped by a stand-in built to say no to it. Removal proofs. Core: none.
- **W22-N4 (the label; nothing that decides reads it).** One constant label "Written by a model from commit <short>;
  orientation, not evidence; the quoted lines are what to check", and the freshness words "written at <short>, N
  landings ago" or "stale: the files it describes changed since". Tests: (a) every path that prints analysis text (plan
  brief, the agent's prompt section, the set-up report, `map ask`) prints the label and the freshness words with it, in
  the human text and inside the agent's prompt text; (b) a static import test like `tests/test_import_order.py` refuses
  any edge from the deciding set (mergejob, the gates, risk, scope, reach, the trace, evidence, the page's checks, the
  approvals) into `analysis`; (c) the grade, the trace check and risk give the same answer on the same change with the
  store present and with it deleted. Removal proofs: drop the label from one path, add one import into mergejob in the
  test's temporary copy, and each test fails. Core: none (the label constant lives in analysis).
- **W22-N5 (the bound on cost, and the default is no).** Settings read from main, in `docs/SETTINGS.md` with kinds:
  `analysis` (off by default), `analysis_runs_per_day`, `analysis_paragraphs_per_landing`. Order: the most imported
  areas first (the map slice's order). Partial coverage is a first-class state: every rendering says "N of M areas
  described". After a landing only stale paragraphs are re-written, capped per landing; the rest wait and show as stale.
  Set-up shows the estimate (areas, writer and checker runs, hours at `agent_timeout_minutes`) and asks; pressing Enter
  means no analysis, and with the setting off plan brief, the slice and the page are byte for byte what they are today
  (a test compares). A 300-area fixture with a cap of 40: the 41st run is not started and the page says so. Removal
  proofs. Core: about 6 lines (`DEFAULTS` keys, `RULE_KEYS`).
- **W22-N6 (orientation reaches planners and builders).** `plan brief` adds, for each area the trace names, that area's
  fresh paragraphs (bounded like `MOST_MAP`; stale ones by name only, never their text) and the business terms recorded
  for the area, each with its verified quote; the map slice gets the same as an extra section after the measured slice
  (`agents.map_section`), never before it. A functional spec given to an existing project then picks it up: the planner
  reads the area's description beside the measured facts. Tests through the real `plan brief` and the real prompt text
  of a spec writer: setting off, nothing new; on, the section is after the measured part, with the label and freshness
  in the prompt (W22-N4), and a stale paragraph's text is absent. Core: about 10 lines (the section in `map_section` and
  in plan brief's build, guarded by the setting, plus the call that schedules a refresh after a landing, guarded and
  capped).
- **W22-N7 (the report after set-up, in plain words).** After adopting an existing project set-up prints, from the
  store's numbers: the size read, the share of imports followed, how many areas were described, which tool wrote and
  which checked, how many paragraphs the checker dropped, the estimate to finish, and one kept paragraph beside one
  dropped paragraph with the reason (if nothing was dropped yet it says "the checker has dropped none so far" and shows
  a labelled sample of a deliberately wrong paragraph from the kit's own seeded test, so the owner sees what a drop
  looks like). Example, in round numbers made up for the example: "I read your code: about 300 areas and about a million
  lines, and most imports followed. I described the 40 most used. <tool> wrote them and <other tool> checked them; it
  dropped a few because their quoted lines did not support them. Kept (billing): '...' [src/billing/invoice.py: def
  post_entry(x):]. Dropped (shipping): '...' (the line quoted is not in that file). These are orientation for the
  planner and the builders; nothing that decides a merge reads them." Test through the real interview with stand-in
  tools: both paragraphs, the numbers equal the store's, Enter gives no analysis and no report section. The report is in
  the analysis package (adoption holds 1,597 of 1,600). Core: none.
- **W22-N8 (search by meaning: `factory map ask "<question>"`).** One agent run turns the question into at most 8 search
  terms (identifiers, synonyms, the business words from fresh analysis paragraphs); `map find` (`mapquery/find.py`,
  bounded as it is) runs for them; one more round is allowed with terms the model chose from the first hits; the answer
  prints the terms used, the hits with their lines and "approximate: the terms were chosen by a model". Hits from
  analysis text are leads, shown after the hits that came from the code, each marked as a lead. No download, no service,
  no key; the subscription's own tool. A local model for likeness is not built: it needs a runtime and weights (hundreds
  of MB to a few GB), the kit is standard library only, and per-landing re-embedding is a second staleness. Tests with a
  stand-in model tool: the answer holds its terms and exactly the hits `map find` gives for them on that commit; with
  the analysis off it still answers from the code; a model that returns nothing or garbage says "no terms" and runs no
  search; at most two runs per question. Removal proofs. Core: about 3 lines (the command in the parser).

What only a real run shows (a recorded run on a real project of 100k to 1M lines, subscriptions only; the design is not
called good before it): the useful-and-true rate of 30 paragraphs graded by hand; the checker's drop rate and whether
the two families disagree on wrong paragraphs (10 seeded among 30); real runs and hours per 100k lines for writer and
checker and what the per-day cap does to the time to cover a million lines; how many quotes are refused for the COMMON
limit at scale; whether planners cut better with the orientation (the same spec planned with and without, read by a
person); how often a stale paragraph is re-written and what a landing costs; what `map ask` finds for 20 real questions
against what a person finds with `map find`.

Not built, and said so: a model-written summary read by anything that decides; likeness search by a local model or any
paid interface; an analysis of data jobs (tables and queries held in text). Core lines in all: about 35 to 45, all hooks
(`DEFAULTS` and `RULE_KEYS` rows, the guarded section in `map_section` and plan brief, the guarded refresh after a
landing, the commands in the parser); everything else in `scripts/analysis/` under its ceiling. Order: N1, then N2 and
N4 together (the guard test is written before the writer can print anything), then N3, N5, N6, N7, N8; the real run
last.

### Infrastructure for AWS and Cloudflare (builder 17)

The owner's words: "we should also set up some chats to manage infra and resources, especially AWS, Cloudflare, whatever
is required", and "all this needs to be built and included". Today the kit runs the project's own deploy commands
(`staging_cmd`, `verify_cmd`, `production_cmd`, `rollback_cmd`, `running_cmd`, `services`, `secret_cmd`), creates no cloud
resource, has no infrastructure role, and Cloudflare appears nowhere. `cloud/machine.json` is a template for a checks
machine that has never run in a real account. Its package is `scripts/infra/` (about 1,000 lines; first ceiling 1,200);
about 60 lines in the core: the settings and their checks in `common.py` (about 25), the call in the merge job's release
step and the plan status in the pass (about 15), the page item hook (about 20).

Rulings for this part, each with its strongest case against:

1. **Changes as code, in files under `infra/` of the project, in OpenTofu's format.** *Against:* a general-purpose program
   (CDK, Pulumi) is more expressive, and each provider's own template is what it knows best. *For:* one declarative format
   covers both providers (CloudFormation cannot do Cloudflare); a saved plan file has the machine-readable JSON the page's
   words come from; applying a saved plan refuses a state that moved. A program run at plan time with credentials is the hole
   the kit closes everywhere else. The kit never imports the tool: it runs three commands the project names
   (`infra_plan_cmd`, `infra_apply_cmd`, `infra_drift_cmd`, with `infra_cost_cmd` optional), so Terraform works unchanged.
2. **The agent holds no credential and applies nothing.** It writes `infra/**` in a pull request in the sandbox, which has
   no provider credentials, and can only format and validate offline. *Against:* an agent that cannot plan cannot test its
   own change. *For:* a plan reads the real account, and a plan role is not an agent's to hold; the machine plans, and the
   agent reads the plan's words and fixes its change.
3. **The page's words come from the plan's own data, never from the agent, and what is not known is said and counts as
   needing the owner.** *Against:* a reader that says "unknown" often is noisy. *For:* "cost: unknown" read as "fine" is how
   a bill is made.
4. **In the first version the owner approves every apply, staging included.** *Against:* an owner who presses ten times a
   day stops reading. *For:* the first version has no real run behind it; applying staging by itself is a later setting,
   off by default, decided after a real account has shown what a plan looks like.
5. **A deletion of a data store and a widening of access are refused outright unless a second, separate record exists.**
   *Against:* a list of resource types goes stale as providers add types. *For:* the list is data in a file the owner approves
   like the settings, and a resource type the reader does not know that is deleted or replaced counts as unknown (ruling 3),
   which needs the owner too.

- **W22-I1.** The contract and settings: `infra_dir` (default `infra`), `infra_plan_cmd`, `infra_apply_cmd`,
  `infra_drift_cmd`, `infra_cost_cmd`, `infra_backend` (the state's one allowed place), `infra_spend_limit` (per month;
  empty means none is set, which the page says), `infra_drift_hours`. Read from main only, and refused unless
  `checks_on` is the separate machine (the apply's credentials must never sit on the computer the agents run on);
  checked by the settings check in plain words; the commands run through `release.run_at` in a clean checkout, never the
  working tree. Test: `factory.py settings-check` and a machine pass with each wrong value (a command that does not
  exist, a negative limit, a non-number), each refused in words that say what to do.
- **W22-I2.** Lint before any plan: refuses `local-exec`, `remote-exec`, the `external` and `http` data sources, a
  provider or module source that is not pinned to an exact version (a range, a branch, `latest`), a module from a path
  outside the repository, and any `terraform` or `backend` block that is not the one the owner set (the state may not
  move somewhere the owner did not name). Every git the package starts goes through the kit's one git function (the test
  that fails when a file under `scripts/` starts git another way counts `scripts/infra/` from its first line), and every
  other command through `common.run`; a test of this task fails when a file under `scripts/infra/` imports `subprocess`
  or calls `os.system` or `os.popen`. Test through the merge job's grade of the pull request: one change per banned
  form, each refused with the file, the line and the plain reason; a clean change passes; removal proof: each rule
  removed makes its test fail.
- **W22-I3.** The plan reader: plan JSON to plain words: counts of made, changed and removed, the names of what is
  removed or replaced and why, the cost from `infra_cost_cmd` (or "cost: unknown, so it needs you"), and every field the
  reader does not understand named as unknown. Deterministic: the same plan gives the same words. The plan file a
  project command wrote is read with `tree_read`, which never follows a link: a plan file replaced by a link to a
  credential file is read as nothing and named (test with a planted link; removal proof: read with `open()` and the
  planted link is read). Test: golden pages for four plans (a DNS record, a bucket made, a database replaced, a plan
  with a resource type the reader has never seen), read through the page; the unknown type is shown as unknown and the
  change is not offered as fine.
- **W22-I4.** The refused list, as a file in the package the owner can read and a project can extend only through a change the
  owner approves: delete or replace of a data store (AWS: database instances and clusters, S3 buckets, DynamoDB tables, EFS
  file systems, queues holding messages; Cloudflare: R2 buckets, D1 databases, KV namespaces) and of a DNS zone; widening of
  access (a public ACL or bucket policy, `0.0.0.0/0`, a wildcard IAM policy, a Cloudflare Access policy open to everyone, a
  security group or firewall rule opened to the world). Decided from the plan's resource type and action, never from words.
  Test: for each, a stand-in plan; the change "needs a second yes" and a pass with only the first record applies nothing; with
  the second record (the task marked `data_change` and a separate owner record worded "Yes, remove X: its data cannot be
  recovered") it is offered. Removal proof: the list emptied makes the test fail.
- **W22-I5.** The plan status and the page's item: the machine runs `infra_plan_cmd` on the pull request's head with
  read-only credentials, posts `factory/infra-plan` with the plan's hash, and the page shows the plan's words with one
  button, "approve this plan" (where the page has no buttons, the one command to copy that `release_items` prints
  through `page.press_sentence`; both forms are tested). The approval is a record for item `infra/<card>/<plan hash>`: a
  changed plan has a new hash, so the old approval is void. Test through the machine's pass and the page: plan, press,
  change the plan, next pass: the press is not used, the page says why in words and offers the new plan; the old press
  never applies the new plan.
- **W22-I6.** The apply: by the checks machine through the release path, as a step before `staging_cmd`; only the saved
  plan whose hash was approved; the environment holds only that environment's apply secrets (`release_env`, a new
  service kind `infra` with a `plan` and an `apply` role), fetched by `secret_cmd` and scrubbed from every output
  (`services.scrub`); a stale plan (the state moved since) is refused and the page says "the account changed since the
  plan: planned again, please look again". Each of the plan and apply commands is a project command: `job_guard` (the
  tree's commit, what steers git, every link in the tree) runs after each, and the release pass's own `git_watch` is the
  watch, not a second one. Test: the stand-in records its environment: only that environment's apply secret names are
  present, a plan secret is absent from an apply and the reverse; a canary secret value never appears in any status,
  page, log or card; a state-moved stand-in is refused and planned again. Removal proof: the hash check removed applies
  a changed plan.
- **W22-I7.** Integration with the release path: nothing applies without the record; a failed apply opens the machine's
  own repair card by the same rule as a failed staging (one card per run of failures, the card lands alone while
  landings wait); production's apply waits for the owner's promote of that version exactly as the release does today; an
  apply cut off in the middle is readable the same way as `stopped_mid_release`. A merge halt stops plan and apply as it
  stops staging and promotion today, and the controls of W22-M3 (pause everything, pause the infrastructure role) are
  honoured by both (test: halt mid-walk, the next pass runs no plan and no apply; lift it and it does). Test through the
  machine's pass: a failed apply, a kill after the apply and before its status, a retry; the intent is written before
  the apply with the previous plan's hash.
- **W22-I8.** The drift check: `infra_drift_cmd` (a refresh-only plan) on the machine every `infra_drift_hours`; a difference
  opens one urgent card per run of drift (the run rule of `selfreport.streak`) that says in words what changed outside the
  factory and offers "put it in the code" (a card to change `infra/`) or "undo it" (a plan that goes back, needing the
  owner's approval like any plan). It applies nothing by itself. Test: a stand-in whose drift output differs; one card however
  many passes repeat it; a fixed drift ends the run and a later drift opens a new card.
- **W22-I9.** The spend limit: the cost of a plan plus the cost already known, over `infra_spend_limit`, is refused outright with
  the numbers in words; an unknown cost is "unknown" and is treated as risk/spend (owner) in the page and in the record the
  owner is asked for. Test: under, at and over the limit; no cost command; a cost the command prints in a form the reader
  cannot read (unknown, not zero).
- **W22-I10.** The `infra` card kind and the sandbox: a card whose paths are `infra/**` is an infra card; `infra/**` is
  a risk path with a new label `risk/infra` whose policy is owner for production. In a container the card is built with
  no provider credential in reach (a test plants a canary in `secret_cmd`'s store and runs the agent's tick: not
  present). On this computer (`sandbox.where`: `this-computer`) the factory gives the card no provider credential
  either, and says in the card's start line and in doctor that the agent has the reach of the owner's account, including
  any provider sign-in on this computer, as every card there does (the same sentences doctor already says about where
  agents run). The infrastructure role is not refused there: that is the shape of a laptop with no container and the
  checks on the cloud machine, and refusing it would protect nothing a builder card does not already reach. What holds
  in both shapes: the card can only write the plan's files, and the apply runs only on the checks machine with
  credentials that exist only there (W22-I1 refuses the settings otherwise). Test through the runner's tick and the
  merge job's grade: in both shapes the card starts, its start line carries that sentence where the agent runs on this
  computer, and nothing the factory passes it holds a provider credential (the canary); the card is labelled, graded by
  the lint (W22-I2), and cannot land without the plan's approval; removal proof: the sentence removed from the start
  line fails the this-computer case.
- **W22-I11.** Roles and documents: `cloud/infra-roles.json`, a template for the read-only plan role and the apply role per
  environment in the style of `cloud/machine.json`, marked as not run in a real account; a one-time instruction for the owner
  to make a Cloudflare token scoped to one zone and store it with the command the kit prints (nothing pasted in a chat);
  `docs/INFRA.md`. Test: the document tests hold the words; `factory.py doctor` prints the store command for a missing infra
  secret and never asks for the value.
- **W22-I12.** One step in the demo walk through the stand-in: an infra change is planned, the page shows its words, the owner
  approves, the stand-in applies it, and drift on the stand-in opens one card. "Every step is done" on the merged tree.
- **As built, where the build differs from the text above.** (a) The plan is made only for a pull request the factory
  created (a `task/<n>` branch from a factory account), not for every open one: a plan runs a project's code with plan
  credentials. (b) The plan's cost reaches the reader as `<plan file>.cost`, written from `infra_cost_cmd`'s output
  (a number, or the word `unknown`). (c) The apply is a step of the release path's `failed_steps`, so a failed apply is
  a failed staging (the same card, pause, retry and halt); the account having moved is exit code 3 of
  `infra_apply_cmd`; the saved plan sits in `.factory/infra/<hash>/` and is applied only with the owner's record for
  that hash. (d) `job_guard` is not run after the apply: the release path's own `git_watch` is the watch, since the
  checkout is gone when the command ends. (e) After a stale apply nothing plans again by itself: the words say to make
  the change again. (f) Known spend is the sum of the costs of the plans applied so far, kept as files beside the saved
  plans, and the limit is therefore for the account's life, not per month. (g) Drift is a refresh-only plan that
  writes its plan where `FACTORY_INFRA_PLAN` says; a plan with anything made, changed, removed or replaced is drift;
  one card per run of drift. (h) The apply runs once, at the step before staging, on the one account the command names; production
  starts none.
  (i) The plan and cost commands of a change run only behind the probed container wrapper, with a built environment
  (`env -i`, a short allow-list and the plan environment's own secrets, passed through a 0600 file the inner shell
  reads and removes first, never on a command line); with no probed wrapper nothing runs and the status says why.
  (j) The words the owner approves come from `infra_show_cmd`, the tool's own reading of the saved binary plan, and
  the approval is bound to the SHA-256 of that binary; a plan, show or cost command whose first word is a path in the
  repository is refused. (k) `infra_allowed_sources` (the owner's list of providers, from main) is read by the lint.
- **W22-I13 (added from builder 8's finding).** The checks machine's own set-up. Today `cloud/machine.json` makes the
  machine but the template installs no container tool, no image, sets no `FACTORY_GRADE_WRAPPER`, installs no kit and
  fetches no landing token; all of it is operator work (`docs/MACHINE.md`, set-up step 6). The recommended shape for a
  real project is agents on the owner's computer and the checks and the signing of approvals on this machine, so the
  machine must come up able to work. The template's start-up script installs the container tool and the kit at a pinned
  version, builds or pulls the named image, sets the wrapper command, and reads the landing token from the secret store
  by name at each start (never into the template, a log or an image), then runs `factory machine --once` and reports the
  result to the page before it lets the timer run the loop. Test: `tests/test_cloud_template.py` gains cases that read
  the template and refuse one whose start-up script has no step for each of these, that puts a secret value in it, or
  that gives the machine a release permission directly; `factory doctor` run on a machine whose wrapper or token is
  missing says so in words and what to do: it reuses the sentences doctor already says about where agents run and where
  the checks run, and adds one for each missing step (no container tool, no image, no wrapper, no kit, no landing
  token). The wrapper stays required on the machine whatever `sandbox.where` says. The template stays marked as never
  run in a real account until a real run has shown it. The mount probe (from reviewer 3's look at wrapper mode): today
  the kit never checks what the operator's `FACTORY_GRADE_WRAPPER` mounts; doctor's check is a text test, and a wrapper
  that mounts the whole disk or runs privileged passes it. Before any grading, in the machine and not only in doctor,
  the kit runs a small command through the wrapper that reads its own mounts, whether it is privileged, and who it runs
  as, and refuses to grade when anything but `{work}` and the per-run `{home}` is bound in from the host, when the
  container is privileged, when it runs as root (uid 0), when it holds capabilities it does not need, when it switches
  off the confinement the runtime gives (an apparmor or seccomp profile set to unconfined), or when a read mount reaches
  deep into a system folder (two levels down, such as `/usr/lib`): a container that runs as root leaves root-owned files
  in the work folder that the kit cannot clean, and a setuid file it leaves in a host mount is setuid-root on the host.
  The refusal names what it found in the owner's words; the result is remembered per wrapper text so the probe is not
  run before every command; doctor runs the same probe and shows its result. The kit's own wrapper, when this wave makes
  one, runs as the operator's own user with all capabilities dropped and no new privileges. Test with a stand-in wrapper
  that reports each wide shape (a host mount, a privileged container, uid 0, an extra capability, confinement switched
  off, a read mount two levels into a system folder): each is refused with its own sentence and nothing is graded; a
  narrow wrapper is graded; the result is remembered for the same wrapper text and probed again when the text changes;
  doctor shows the same result. Removal proof: the probe removed grades under the wide wrapper. What only a real
  container shows goes to `docs/REAL-RUN.md`.

Must not weaken: a model proposes and a program acts; no agent holds or sees a credential (the sandbox's environment, the
scrubbing of every output); every apply is the owner's record for the exact plan; the second yes for data and access; the
rule that the machine, not the agent, writes the page's words.

What only a real account can show, said plainly and not closed in this wave: that the plan reader matches the plan JSON of
real providers (field names, replace reasons, sensitive values); that the plan role is truly read-only and the apply role no
wider than the change needs (the templates have never run); Cloudflare's behaviour (zone settings, certificate issue and its
timing, token scopes per product); the accuracy of any real cost command; what a real drift run calls drift (computed
fields, defaults); a failed apply half-way (partial state) and how to recover; provider rate limits; short-lived
credentials and role assumption; remote state locking under two runs; that the refused list covers the resource types a real
project uses; that the machine template's start-up script works on a real image.

## Found by the extra go-ahead round on the fourth landing

Fresh agents, who had seen no earlier report, ran thirteen slices on the fourth landing's commit (`4e759c1`): three on
a new project, three on a half-built one being adopted, two on a very large one, a new developer with only the
documents, real work on a developer's own computer, a change that tries to steer git, and two reviews of the whole
tree. They tried 572 cases and reported 118 findings; a second agent then tried to refute each, and 64 stood: 4
blockers, 44 gaps, 16 small. The round does not count towards the go-ahead (the owner's order puts the fifth landing
first); it was run to find faults early, and every finding below is work of this wave. Each builder first sees whether
its finding still shows on the working branch, since some were fixed after the landing; a fix needs a test through the
real path that fails when the fix is removed, and a pass from the reviewer named. The words after each title are the
verifier's own.

### Git and the scan under attack (builder 6; reviewer 3)

- **W22-G3-01. Privacy scan and evidence diff are blind to files marked -diff in .gitattributes (scan_nodiff /
  scan_rootattr) (blocker).** The no-command variant (scan_nodiff, exit 1 in my copy) needs no hostile command. The
  owner's main holds an ordinary attribute line, 'src/*.txt -diff', and a PR that adds a GitHub token in src/notes.txt
  gets factory/scan success 'no leaks in the change' and merges. The control without the attribute is refused.
  leaks.scan_diff passes --no-ext-diff and --no-textconv, so the kit's intent is that the diff is read the same
  whatever the attributes say. It never passes --text, so git prints 'Binary files differ' for -diff paths.
  evidence.py has the same gap. Generated, lock and minified files are commonly marked -diff, so the scan has a silent
  blind spot on the main secret and privacy gate. The root-attributes plant (scan_rootattr) also reproduces, but the
  no-command variant alone is enough to confirm.
- **W22-G3-05. git_control drops every setting whose value contains 'line:' (line_filter) (gap).** I reproduced it
  against my own copy (exit 1). The filter in common.git_control, `'line:' not in x`, tests the whole
  'origin<TAB>key=value' line. It is meant to drop only the 'command line:' origin. Any value containing 'line:' (for
  example 'outline:', 'Online: x') is therefore never watched. In the run, job 1 merged with filter.x.smudge planted,
  and job 2's checkout ran the planted driver as the kit. This is a plain substring bug in a check the document says
  refuses a job when 'what steers git' changed, and the plain case is refused. It is limited by the documented
  non-boundary status in practice mode, so I rate it a gap, not a blocker.
- **W22-G3-42. Guard checks only the separate -c spelling of git config; --config-env is allowed (gap).** Reproduced
  for hook.decide. Correction to the finding: real git rejects the attached form (-ccore.hooksPath=... gives 'unknown
  option'), so that part is not a bypass. git --config-env=credential.helper=VAR is valid git (the failure I saw was
  only the missing env var), and hook.check_git only matches the exact word -c, so it is allowed. Command-line config
  outranks the GIT_CONFIG_* the runner sets. The hook is documented as best effort, but this is a plain sibling
  spelling of a rule the hook states.

### The scan on a large tree (builder 2; reviewer 3)

- **W22-G3-03. scan . hangs silently forever on a named pipe in the tree (blocker).** Reproduced (still running at
  25s, no output). leaks.files() uses os.walk, which lists a FIFO among the file names, and pieces() then does
  open(path,'rb'), which blocks forever. Nothing in the scan skips non-regular files or names them as unread. The PRD
  (line 86) names a scan that runs with no sign of life on a large code base as a failure to avoid. A FIFO left by a
  build or dev server is a realistic state, and the same scan is the gate's secret check.
- **W22-G3-18. scan --history on a huge root commit: whole patch to temp disk, silent, 10-minute limit not honoured
  (gap).** Reproduced (a very large temp file, and no 'history:' line until the batch had ended). scan_history in
  scripts/sfk/leaks.py writes a whole batch of git log -p to a temp file via subprocess.run, then checks the time
  limit only after the batch; a squashed or imported root commit is one batch. COMMANDS.md says the history scan is
  bounded and stops at ten minutes and says so. Memory is bounded but disk and time are not, and nothing is printed.
  It completes eventually, so I rate it a gap rather than a blocker.
- **W22-G3-19. scan and scan-diff refuse on garbled or unusable settings though they need none (gap).** Reproduced
  (exit 1). COMMANDS.md line 47 says scan, scan-diff and the other file-only commands need no settings. In
  scripts/factory.py main(), load_config and kind_problems run before dispatch for every command except those handled
  in dispatch.early, and scan is not in early. A truncated config.json or parallel:'many' therefore makes scan refuse,
  though the owner can still run it with no settings file.
- **W22-G3-16. A key in a pull request title is not kept as a finding and lands unreported in a commit subject
  (gap).** Ran clean, exit 1. adopt._found_now makes findings only from observation text containing 'privacy scan'.
  The title check (mergejob.py:2457) emits a different text, so no finding is kept. After the old queue squash-merges,
  the key is in the commit subject on main and findings() scans diffs only (scan_diff), so nothing is said. This is a
  real path, but the secret was disclosed in the PR title before merge, so impact is modest.

### Adopting a half-built project: the first day (builder 5; reviewer 2)

- **W22-G3-06. The old process's own `Task:` trailers make the first machine pass report main as failing (gap).**
  Reproduced (exit 1, tests rc 0). The kit defines landed as a `Task:` line on main, so old commits carrying that
  trailer are counted as landed and the machine pass fails main for a missing manifest. The page then says 'Fix main
  first'. This contradicts the adopt promise that the factory acts only on what it created. It needs a project whose
  old process used the same trailer name, so it is a gap rather than a blocker.
- **W22-G3-07. A flaky project check makes install and set-up blame themselves, undo everything and say 'broke your
  own check' (gap).** Reproduced. install.py runs each check once before and once after, with no rerun. A flaky test
  that fails on the second run gives the wrong blame, and the same check passes by hand straight afterwards. Nothing
  is lost, but the message is misleading.
- **W22-G3-08. Set-up run from a working copy that is behind main silently reverts a setting that was just merged
  (gap).** Reproduced. Set-up takes its defaults from the local config, so a second run from an unpulled copy proposes
  a pull request that drops project_checks. It does not say it is removing anything. The owner can see the diff in the
  pull request, so the harm is limited.
- **W22-G3-09. When set-up or install undoes itself because a named project check turned red, the refusal shows none
  of the check's own output (gap).** Reproduced. put_back_message prints only the command name and the check's output
  is never captured. Because everything is undone, the owner cannot rerun the check to see why it failed, so a retry
  fails the same way with no clue. A docs lint that refuses placeholders is a realistic project check.
- **W22-G3-49. The web page does not show the project's own ids that the issue page and the summary show (small).**
  Reproduced. The issue page shows 'PRJ-102 #501 Export' and the web page shows only '#501 Export'. SETTINGS.md says
  id_pattern exists to keep the project's own ids. It is a cosmetic inconsistency between surfaces.

### Timers and the cut-over (builder 15; reviewer 6)

- **W22-G3-02. Timer written in YAML's inline form is invisible: cut-over steps 1 and 2 pass (blocker).** Ran clean,
  exit 1. adoption/timers.py uses TIMED = ^\s*schedule: and readers/workflows.py uses the same line test, so a valid
  `on: {schedule: [{cron: ...}]}` file that merges with a secret token is never listed, and cutover prints steps 1 and
  2 done. EXISTING-PROJECTS.md says cut-over is not done while a merging workflow still runs on a timer. The inline
  form is rare but valid. The miss fails toward the old queue still merging.
- **W22-G3-10. Step 1 held by a timed merge workflow: page never names the workflow (gap).** Reran on my copy (exit
  1). The command says main still has a timed workflow, but the page only says to take the old queue label off, even
  when no change carries it. Neither 'timer' nor 'nightly' appears on the page. The owner is sent to do something
  already done.
- **W22-G3-11. Scheduled merge workflow in YAML flow style / quoted key not seen as a timer (gap).** Reran on my copy
  (exit 1). timers.TIMED is r'^\s*schedule:' and the readers/workflows.py scan uses a similar pattern. Both miss `on:
  { schedule: [...] }`, a valid GitHub workflow. Step 1 then prints 'done: the old queue is frozen' with a token-using
  scheduled merge on main. The docs and changes/g8 say every timed workflow on main is held. Flow style is uncommon,
  but a real project can have it and the step gives a false pass.
- **W22-G3-50. Doctor says the project's timer workflow needs nothing from the owner, while the cut-over is held by
  that same file (small).** Reproduced. Doctor says 'Nothing to do for the factory', and cutover step 1 refuses until
  nightly.yml is removed or listed in timers_checked. Doctor does not mention the cut-over. The doctor line is true
  for normal running, so the harm is a mild inconsistency.
- **W22-G3-12. Post-cut-over card by a non-writer vanishes silently; FACTORY TRUST ignored (gap).** Reran (exit 1).
  adopt.cards drops the card before flow.py runs. In the ordinary flow, flow.outsiders says so in a comment and
  FACTORY TRUST clears it (FORMATS.md). After the cut-over the project is meant to be 'ordinary' (adopt.cards
  comment), but here the card is not shown, not answered and not trusted. SETTINGS.md does say only writers' cards
  count, so dropping it is by design. The silence and the unused FACTORY TRUST are the gap.
- **W22-G3-51. Settings on main valid JSON but not an object: wrong advice (small).** Reran (exit 1). `[]` on main
  gives 'the page's issue is not recorded on main: run set-up again' for page and cutover --back, where `{oops` gives
  'undo the settings change that broke them'. mergejob.rules_config raises SettingsRefused for both, so the advice
  differs for no reason. It is wrong advice, but only in the wording.
- **W22-G3-52. Runner starts agents under main settings with a wrong-type value the machine refuses (small).** Reran
  (exit 1). With merge_mode: 7 on main the runner starts spec writers, while machine_once refuses. With non-JSON main
  it starts none. runner.after_pass checks the rules only after the tick, and the page then says stopped, which is by
  design. Agents running while nothing can land is low harm, so this is an inconsistency and not a safety break.
- **W22-G3-53. `cutover --back` leaves the lander-factory settings change open and unmentioned (small).** Reran (exit
  1). back() only opens an undoing change when main already says lander: factory. An open change #15 from step 7 is
  left alone, and the page does not name it. COMMANDS.md says 'Settings on main stay as they are', and a later merge
  is caught by the 'undo the cut-over again' note. So it is an omission in the page, not a breakage.

### Beside the old process (builder 16; reviewer 2)

- **W22-G3-13. Old queue's label stays on a new unapproved head while settings on main are refused (gap).** Ran clean,
  exit 1. In mergejob.machine_once, rules_config raises SettingsRefused before the withdraw_label loop. The comment at
  that loop says a halted, stopped or red pass hands no stale head to the old queue. The label stays on the new head,
  so the old queue can merge a version nobody approved. withdraw_label needs only old_queue_label, which the base cfg
  already has. A settings typo on main is a real state. Narrow, but it breaks the code's own stated invariant.
- **W22-G3-14. Health counts the old process's decision issues and leftover branches (gap).** Ran clean, exit 1.
  health.github_readings filters PRs by created_by_factory (comment: the old process's pull requests are not counted),
  but the decision issues (any issue labelled `decision`) and local_readings custody branches (prefixes wip/, review/,
  task/, older than 24h, no PR) are not filtered. An old team's wip/ branch or `decision` issue turns health red, and
  the page shows roadblocks for things the factory did not make. The docs do not promise this explicitly, so it is a
  gap and not a blocker.
- **W22-G3-15. A change observed as would-fail, then merged by the old queue, vanishes from the page (gap).** Ran
  clean, exit 1. adopt.counted_merges requires passed_gate (scan and test success) before a merged factory PR is
  counted. Both landed and merged_without_approval depend on it. A merged change whose own gate failed is on main and
  the page has no landed entry, no item and no note. The kit says a change lands only if the gate passes, so a merge
  that skipped a failing gate is the one an owner most needs told.
- **W22-G3-17. Edit history of the factory's own marks on the page issue is not checked (gap).** Ran clean, exit 1.
  marks.find checks the author login only. The kit already uses gh.comment_editors (flow.py:262, selfreport.py:45) to
  reject edits by others on the card state and machine-card mark, so the intent exists. Anyone with write access can
  edit the factory's comment while its author stays unchanged, which hides a secret finding or makes cut_over() true.
  That is a real inconsistency, though it needs an account with write access to edit the comment.
- **W22-G3-54. 'An approval was withdrawn' is the stated reason when an approved change would now fail (small).** Ran
  clean, exit 1. factory/merge says 'waiting for approvals: an approval was withdrawn' although the approvals stand.
  The real cause appears only on factory/observe. The wording is misleading but nothing wrong is merged or hidden.
- **W22-G3-55. Two documents disagreeing about two ids: only the first is said (small).** Ran clean, exit 1.
  disagreements_counted records 2 findings in 1 group, and the page names only PRJ-102 with no count and no mention of
  PRJ-104. The owner is under-informed, but one disagreement is shown and the owner is pointed at the two documents.

### The code map (builder 9; reviewer 5)

- **W22-G3-20. A kept map with one missing file is never repaired, and the commands that should say so report all is
  well (gap).** Reproduced. `builder.kept()` checks only map.json, so a map folder missing index.tsv counts as kept.
  `map build` and `map check` say all is well. `plan check` swallows the reader's error and refuses every plan with no
  remedy. The kit's own build is atomic (temp folder, then os.replace), so only outside damage can cause this, such as
  a sync or clean-up tool or a partial copy. That makes it a real but rare state, so I rate it a gap, not a blocker.
  The cache is the kit's own state and it should notice and rebuild, or say to use --again.
- **W22-G3-21. Files the map skipped (oversize or generated) are reported as 'no file or folder' by `map reach`, and
  plan check asks no reach claim for them (gap).** Reproduced on a real CLI path. `map show` says 'not read
  (oversize)' for the same file that `map reach` says does not exist. The plan check calls the largest path '(0
  lines)' while counting tens of thousands of lines. A task naming a generated file that another area imports passes
  with no reach problem and no note. INTERFACE.md says reach must say it cannot tell where it cannot know.
- **W22-G3-22. Languages missing from the table are counted as 'documents and data'; the size limit and owner text
  then treat them as no code (gap).** Reproduced. readers/langs.py classify() returns ('Other','data') for an unknown
  extension. The owner text then says 'about 1 lines of code ... 40,000 more lines of documents and data', and plan
  check says 'covers 0 lines of existing code', so the map_task_lines limit never applies. INTERFACE.md line 136 says
  an unknown kind 'is not data' and the map says nothing it cannot know. `classes` honours that but the map counts and
  the owner text do not. Reach does flag the task as cannot-tell in this case, so I rate it a gap, not a blocker.
- **W22-G3-23. A Python file with a UTF-8 byte-order mark loses all its imports and names (gap).** Reproduced. The BOM
  Python file gets 'SyntaxError: line 1', the rules reader reads its import as nothing, and the importer is missing
  from reach. The TypeScript BOM file is read correctly. BOM files are valid Python and common from Windows editors,
  so a real project can have them. The wrong reach answer is silent.
- **W22-G3-24. tsconfig baseUrl imports are filed as libraries: reach misses the importer and the share stays blank
  (gap).** Reproduced for baseUrl 'src' and '.'. The import is recorded as 'external', reach finds 0 importers, and
  trust stays 'ok'. INTERFACE.md line 134 says names under a tsconfig the map cannot follow are 'unresolved', so reach
  says it cannot tell. baseUrl-only configs are common, so the map is silently wrong there.
- **W22-G3-25. Symbols are capped at 400 per file with no sign of it in the record, map show, or map find (gap).**
  Reproduced. 3,000 symbols become 400, and the record has no cut marker (only the 'too_big' flag, which comes from
  the file's size). `map show` says nothing about a cut, and `map find f2999` has no name hit. The code's own comment
  at readers/rules.py:10 says 'one with more is cut and says so', and it does not. A file under 1,500 lines with more
  than 400 names would show no flag at all.
- **W22-G3-56. When local main is ahead of origin/main, plan check says 'matches no file' for working-copy files and
  does not mention the push (small).** Reproduced. The map uses main's head as last fetched, which COMMANDS.md
  documents. But the message tells the owner to add an existing file under 'creates' and never says the commit is
  unpushed. This is a misleading message, not a wrong result.

### One card from queued to landed (builder 19; reviewer 7)

- **W22-G3-04. A card sorted 'small' whose spec carries an acceptance test waits for ever and nobody is told
  (blocker).** Both repros exit 1 on a fresh copy. The runner's review_need (flow.py) skips review through
  short_manifest, which looks only at the manifest paths. The merge job's short_spec also requires the PR to hold
  exactly task.json and contract.md. A small spec with its acceptance test fails that, so the merge job asks for one
  reviewer (pending 'need=one needs spec'). The runner has already told itself 'no review needed' and runs no
  reviewer. HOW-IT-WORKS says only a small card's manifest lands alone, so the test-carrying spec should be reviewed.
  The short_manifest docstring says the runner and merge job ask one function, but they do not. After 40 passes the
  owner is not asked and the page notes are empty. The hand-label variant fails the same way.
- **W22-G3-26. Two hand-opened cards on the same file are both built while the first waits for the owner (gap).** The
  repro exits 1 on a fresh copy: B's builder starts while A waits at stage/human, and after A lands B's grade says
  'conflict with main'. runner.overlaps considers only other cards at build, gate or review. The queue treats every
  open card as live and so waits correctly. README and HOW-IT-WORKS promise no two live cards on the same files, and
  the overlaps docstring says it covers the cards the queue did not open. A hand-opened card waiting for the owner is
  left out, so the promise is broken for it. The effect is a wasted build and a conflict rather than a corrupt main.
- **W22-G3-27. A GitHub error on the runner's own note spends an attempt on work that did not fail (gap).** The repro
  exits 1. Debugging the card's comments shows 'attempt spec_fails +1 (spec_writer, started)', then 'run ended', then
  'step error: HTTP 502', and no void or give-back for the writer. The card ends with spec_fails 1 and fails 1, and
  the page shows 'attempts spec 1/3, build 1/3', although the same path without the blip shows 0/3. Neither run
  failed. The kit says a wait uses no attempt and voids the attempt for other interrupted runs, and it does not here.
  Repeated blips would spend attempts and could park a card that never failed.
- **W22-G3-57. After the owner presses HOLD the page also says the hold 'was not used' (small).** The repro exits 1 on
  a fresh copy. The same page carries the card row 'held by the owner ... listed again after 72 hours' and the
  roadblock line 'your hold on Export was not used ... this needs a look'. A person who pressed hold reads two
  accounts of one press, so the page contradicts itself. It is cosmetic only.
- **W22-G3-58. A test that fails for the natural reason (module missing) is read as 'did not run' if its message
  echoes the subprocess stderr (small).** The repro exits 1 and the spec is refused with 'did not run, so it proves
  nothing'. common.py says the no-run patterns are 'anchored to the runner's own lines, so a test's assertion text
  that mentions them does not match'. A multi-line assertion message that echoes stderr puts '^ImportError' at the
  start of a line, and it matches. Echoing stderr in the message is a common way to write such a test. The spec writer
  loses an attempt on a test that did run and fail, though the reason text shows the line, so it is recoverable.

### The owner's life after a landing (builder 20; reviewer 6)

- **W22-G3-28. After a hand hotfix on prod, no release is offered and nothing says why (gap).** Repro runs and exits
  1. release.offers() (release.py:440) requires old prod to be an ancestor of the new version, and promote refuses
  with 'not ahead of prod'. The page shows no offer and no note, and it still says 'released'. HOW-IT-WORKS:400 names
  'production moved on without the factory' as a case the owner must decide, but the message appears only after a
  promote attempt, which cannot be pressed. A silent permanent stall reached through a normal runner and machine pass.
  Recoverable by hand (merge the hotfix to main), so gap rather than blocker.
- **W22-G3-29. Refused settings: issue says Stopped but page_dir files still offer old buttons (gap).** Repro runs and
  exits 1. page.post_stopped (page.py:672) rewrites only the issue body. SETTINGS.md:242 says page_dir is written by
  whoever posts the page, and the runner and machine call post_stopped on refusal. page.json and index.html keep the
  old offer and buttons and never say stopped. The web page is the one the owner presses buttons on.
- **W22-G3-30. With checks_on: machine a dead machine is never reported (gap).** Repro runs and exits 1 through
  runner.tick and runner.after_pass. after_pass (runner.py:1247) skips page.post when checks_on is machine.
  FORMATS.md:479, ARCHITECTURE.md:65 and SETTINGS.md:119 all promise the page says when the loop has gone quiet or
  that nothing is graded. With only the machine writing the page, a dead machine leaves the stale page with its offers
  and no quiet note.
- **W22-G3-31. A background child makes an exit-0 command hang until release_timeout, then called failed (gap).**
  Repro runs and exits 1 (13.3s against a 12s limit). `sleep 25 & echo started` keeps the stdout pipe open, so the
  kit's communicate() waits for the pipe instead of the command's return. SETTINGS.md:271-276 says the group is ended
  when the command returns, so it should return at once. The status reads only 'staging failed' and does not say it
  timed out. A realistic staging_cmd that starts a helper without redirecting output hits it.
- **W22-G3-32. records verify ends in a traceback on a cut-off last line (and says intact when the whole folder is
  deleted) (gap).** The truncated-line half is real. dispatch.py:92 calls rec.entries() after verify, and entries()
  (records.py:90) raises an uncaught JSONDecodeError. This gives a traceback with no verdict, although verify() itself
  handles bad lines and COMMANDS.md says an expected fault prints no traceback and a cut-off tail is found. The
  deleted-folder half is not a fault: deleting records.jsonl and head.json together leaves nothing to compare against,
  and the documents promise only edits, deletions of entries, reorders and cut-off tails. Confirmed on the traceback
  only.

### Set-up, the health check and work on this computer (builder 3; reviewer 5)

- **W22-G3-33. A secret typed as the one-sentence project description is written to README.md in the settings pull
  request (gap).** Reproduced (exit 1). A key in the test command is refused, but a token in the 'about' sentence ends
  up in README.md on the factory/setup branch. The set-up screen scans only json(body) plus files whose `was is None`.
  The README already exists and is only modified, so it is never scanned. The screen's own message says it exists
  because the content would be sent to GitHub in the settings pull request. A later GitHub scan would flag the pull
  request, but the secret has already been pushed. Real path: a new project whose README says nothing, through the
  wizard's about question.
- **W22-G3-34. doctor for real work on this computer prints 'ok real work ... by your recorded choice' and then a
  PROBLEM that approvals are of practice strength (gap).** Reproduced through set-up answers (real, this computer),
  exit 1. FIRST_HOUR.md says doctor prints the ok line and then only notes. For no signing key it lists the note 'Your
  approvals are not protected from the agents here: no signing key is set.' doctor also prints a PROBLEM (setup.py
  approval_lines) for the same condition, and its remedies (sandbox, or practice mode) are the two things the recorded
  choice exists to avoid. The document and the output disagree, and it makes doctor exit non-zero for a recorded
  choice.
- **W22-G3-39. doctor ends with a PROBLEM for the documented this-computer mode when no signing key is set (gap).**
  Confirmed on my own copy. docs/COMMANDS.md shows doctor for the recorded this-computer choice as 'ok real work...'
  plus NOTEs, including 'Your approvals are not protected from the agents here: no signing key is set', with no
  problem. setup.py doctor calls mode_lines then approval_lines (lines 450-451); with mode real, where this-computer
  and no key, approval_strength is 'practice' and approval_lines prints PROBLEM and returns 1, telling the owner to
  use a sandbox or mark practice, which undoes their recorded choice and counts as a doctor problem. README's table
  lists this mode as a supported shape. Reached through `factory doctor`, a real project state.
- **W22-G3-59. The GitHub login check accepts URLs, repo names and punctuation (small).** Reproduced (exit 1).
  `_login` in wizard.py refuses only '@' and spaces, so 'https://github.com/shipbuild', 'shipco/shipshape',
  'ship!build' and an over-long string are written to the settings as accounts.builder. The question asks for 'the
  name in github.com/<login>', and an owner who pastes a URL or a repo name is a plausible mistake. The settings then
  name an account that cannot exist. Low severity.
- **W22-G3-36. With origin set and no settings, status/run/machine give a misleading refusal (gap).** I re-ran the
  repro. With no origin the message is 'There are no settings in this folder yet'. With origin set, the same folder
  gets 'The settings name "main" as the branch ... no branch of that name, or origin could not be reached'. COMMANDS
  says the missing-settings message is the rule, and doctor in that folder prints it, so the commands disagree. Real
  path: init, add origin, run status before the settings merge.
- **W22-G3-37. doctor refuses on invalid-JSON settings despite docs saying it never refuses (gap).** COMMANDS.md line
  230 says doctor 'does not refuse' and is 'the one command that runs with unusable settings'. With a garbled
  .factory/config.json it prints 'refused: ... is not valid JSON ... Run `factory setup`', which contradicts that and
  points to a non-typeable command. The repro exits 1.
- **W22-G3-44. factory setup is not refused inside an agent run and the hook allows it (gap).** Reproduced. The agent
  environment sets FACTORY_ROOT to the real runner root (agents.py:387), so setup run from an agent writes the owner's
  .factory/config.json and the PRD and starter files there. COMMANDS.md says setup is the owner's command, and resume,
  choose and the like are refused in an agent run while setup is not. In the offline run it rolled back at the first
  GitHub step. Whether the settings stay with GitHub reachable is not shown, which is why this is a gap and not a
  blocker.

### Pages, skills and names a new developer meets (builder 11; reviewer 4)

- **W22-G3-35. `factory ...` written as a command but no such command exists (gap).** README.md line 186 and the 'What
  you need' table, and QUICKSTART line 23, tell the reader to run `factory choose where this-computer`. Both pages use
  the full `python3 scripts/factory.py` form elsewhere and never say `factory` is shorthand. `command -v factory`
  finds nothing, so a reader who types it fails. The repro exits 1. Severity is mild because the explanation exists in
  COMMANDS.md.
- **W22-G3-38. QUICKSTART and README omit `protect --apply` (gap).** FIRST_HOUR line 362 puts protect --apply after
  the settings merge and before install and doctor. QUICKSTART steps 3-5 and README never mention it, so a reader
  following QUICKSTART skips branch protection and then expects doctor to report nothing wrong. I confirmed this by
  reading both pages.
- **W22-G3-48. FIRST_HOUR says chat pulls main and sets branch protection; no skill says so (gap).** Ran clean.
  FIRST_HOUR step 5 and its notes say the chat pulls main and runs protect --apply after the merge. No file under
  skills/ mentions protect or pulling main; setup.md step 4 covers only install and doctor. A chat following the skill
  alone would skip branch protection.
- **W22-G3-60. Installed map says skills are under `skills`, a folder that does not exist (small).** The repro shows
  the map text 'installed under `skills`' while ./skills does not exist and .claude/skills does. The wording misleads
  whoever reads the file.
- **W22-G3-47. Setup and plan-intake skills list five owner-only commands; guard refuses seven (gap).** Ran clean.
  hook.OWNER_ONLY has seven names; COMMANDS.md also lists seven as the owner's commands. setup.md says 'approve-local,
  resume, release-card, cutover or merge-job: hand the owner the line' and omits choose and takeover. The planning
  chat is outside the guard, so the skill text is its only barrier. Small, but a real mismatch.
- **W22-G3-64. factory.py docstring omits six commands; agents.py names a nonexistent factory halt (small).**
  Reproduced. choose, hidden, pack, release-card, takeover and demo are in the parser but not in the docstring list.
  agents.py:323 mentions `factory halt`, and the parser has no such command. Documentation drift only.

### The relay and real work on this computer (builder 8; reviewer 3)

- **W22-G3-41. Relay launch path drops jobs.<job>.model and never installs the PreToolUse hook (gap).** Reproduced.
  runner.loop uses relay.launcher whenever relay is on or a sandbox runtime is set (every real run). relay.launcher
  (relay.py:625) runs cfg['models'][side]['command'] as written. agents.launch applies model_for and the adapter and
  adds --settings with the hook. REAL-RUN.md step 1(a) expects the tool to take the model the jobs table names and to
  honour the pre-tool hook, and THREAT_MODEL T11 says the agents' pre-tool hook reads the halt copy. Under the relay
  neither happens. Caveat: the hook would also need the task scope env that safety_env sets, which the relay launcher
  does not set either, so the gap is wider than the finding says.
- **W22-G3-40. Real mode + choose where this-computer: changes grade and land but staging/production never run,
  silently (gap).** Reproduced (exit 1). mergejob.wrapper_missing (line 766) says its rule is the one rule and allows
  a real project with sandbox.where this-computer to grade with no wrapper. Line 2988 in machine_once uses a different
  test (_wrapper or mode != real) and skips release.pass_once with no output. SETTINGS.md says deploy commands run
  with no container wrapper anyway, so the skip has no stated reason. It is reached through the machine pass in a
  documented mode (README, FIRST_HOUR and MACHINE all describe this-computer for real work). Severity gap rather than
  blocker: nothing unsafe happens, but release silently never occurs.

### Plans, settings and names nobody reads (builder 22; reviewer 1)

- **W22-G3-43. factory task-lint ignores spec_design and design_lines that the merge job uses (gap).** Reproduced.
  tasks.lint calls lint_dir(d) with defaults, while mergejob passes spec_design, design_lines, risky and existing from
  main. COMMANDS.md tells the spec author to run task-lint before opening a spec, so with design_lines 20 it refuses a
  15-name list that lands. Reached by the real command line.
- **W22-G3-45. Open question hidden under setext or indented heading passes plan check (gap).** Ran clean. plan.py
  HEADING is r'^#+\s*...' at column 0 only. A setext or ' ## Open questions' section is valid Markdown, and the same
  text under '## Open questions' is refused. Plan files are agent-written and the PRD says the plan check refuses open
  questions. Narrow but real.
- **W22-G3-46. Infinity/1e999 accepted as a valid setting; runner.tick crashes with OverflowError (gap).** Ran clean.
  config_problems reports nothing for non-finite values, and runner.tick (a real loop entry) raises OverflowError
  instead of the plain 'another runner holds this project' sentence. SETTINGS.md says wrong values are refused. A
  non-finite value is a plausible mistake in a settings pull request.
- **W22-G3-61. id_pattern never reaches task ids; tasks.use_id_pattern is unused (small).** Reproduced: only
  plan.use_id_pattern is called, and a manifest id that does not match the pattern passes task-lint. SETTINGS.md says
  the pattern covers a task or requirement id. The factory.py comment shows leaving task ids as card numbers was
  deliberate, so the real fault is the doc and the dead function disagreeing with the behaviour, not unsafe behaviour.
  Nit.
- **W22-G3-62. flow.KINDS per_wave is declared and never read (small).** grep shows per_wave only at flow.py:616 and
  in a comment. The comment says it sets how many cards of a kind a wave may have, but changing it does nothing
  because runner.kind_holds hard-codes one. Dead data with a misleading comment.
- **W22-G3-63. Names with no reader: units, LEFT_OUT, GIT_LOCATION, prove_profile (small).** Reproduced. units and
  LEFT_OUT have no reference. GIT_LOCATION and prove_profile are read only by tests. The prove_profile docstring
  claims a pack-change grade calls it, and that does not happen. Dead code only.

## Not built in this wave, and said so

- Containers set up by the kit.
- The model tools' own sandboxes (the kit neither sets nor reads them today).
- A cloud machine for agents: in this wave agents run on the owner's computer and only the checks and the signing run on the
  cloud machine.
- A judge in a process of its own for the JavaScript and JVM runners.
- The product run as another user than the runner.
- Applying staging infrastructure without the owner's record (a later setting, off by default).
- A hook that stores everything the owner types in a chat (the three paths in are built; the call rate is measured first).

## Proof

- The coordinator's proof for the wave is added when the wave is frozen.

## Fresh start: found by simulating adoption on projects that already had a way of working

Found by three simulations on sealed scratch copies (stand-in tools, no network): 83 findings, 17 serious
([the record](SIM-fresh-start-findings.md)). The owner's instruction: the kit should start building from the code base and not be
confused by old configuration; it should pick up the relevant facts (folders, links, the names and places of keys,
cloud details) and NOT the old instructions and policies; and the owner does not know which way is right, so Kilburn
decides, by measured rules, whether to start in a new home or where the project is, and takes the actions needed once,
on the owner's one recorded yes. THE PRINCIPLE: keep the facts, drop the old process. Hazards the old process guarded
become rules the kit enforces. Nothing of the old world is deleted; it is made invisible to the kit's agents,
detected, and named to the owner. What a real tool loads or accepts is never stated here as fact: each such claim is a
REAL-RUN sentence (R1 to R8 at the end of this section). Every task below: reviewer: to be named by the coordinator.

**Lanes (one builder each, own files).**
- **Lane A, the agent's own folder:** FS-01, FS-14 (`sfk/agents.py`, `sfk/adapters.py`, `modelchoice/probe.py`,
  `freshstart/account.py`).
- **Lane B, the old way hidden or gated:** FS-02, FS-03, FS-04 (new core module `sfk/surfacerules.py`;
  `freshstart/surfaces.py`).
- **Lane C, hazards as rules:** FS-05, FS-06, FS-08 (`sfk/hook.py`, `sfk/leaks.py`, `sfk/agents.py` launch; one
  builder because two touch `hook.py`); FS-07 (`sfk/common.py` settings rows, the deploy question,
  `adoption/cutover.py`).
- **Lane D, set-up that knows it is not alone:** FS-09 to FS-13 (the hooks in `onboarding/wizard.py` and `setup.py`,
  one builder; new core module `sfk/setupstops.py`; `freshstart/older.py`, `freshstart/repo.py`).
- **Lane E, for the owner:** FS-15, FS-16, FS-18, FS-19 (`freshstart/` and docs and skill text).
- **Lane F, Kilburn's own call and its one command:** FS-17, FS-20, FS-21, FS-22 (new core module `sfk/freshcall.py`;
  `freshstart/look.py`, `steps.py`, `newhome.py`, `command.py`).
**Order:** lanes A and D first (set-up must not act on the wrong repository or on an older install's settings, and
agents must stop reading the owner's home), then B and C, then E; lane F's FS-17 after FS-02 and FS-07, FS-20 after
FS-02, FS-07 and FS-10, FS-21 last. **Collisions:** the settings rows of the whole section are added once, by lane C's
FS-07 (`agent_surfaces`, `surface_choice`, `agent_deny`, `deploy_handling`, `destructive_reach`, `signin_dirs`,
`project_required_checks`, `kit_setup`, `fresh_old_files`, `fresh_old_bytes`); `onboarding` has 0 room (3,400 of
3,400), so each task that hooks in moves lines out first, from this list (counted): `signed_in` 47 (`setup.py`),
`repo_address_problems` 17, `detect_repo` 4, `firstrun.github_problem` 17, `hookless_sign_in_lines` 29, `ask_existing`
82 (`wizard.py`; questions and words, nothing that decides); its test holds that `onboarding` did not grow. New
package `freshstart` (own `command.py`, first ceiling about 1,000 lines, the lines moved out of onboarding counted in
it): everything below that reads, lists, prints or asks.

**W22-FS-01. Each agent run has a tool folder of its own, in every mode. MUST. Closes C-08, C-10, C-11; part of C-12,
C-13.** In practice mode an agent's home no longer links the owner's `.claude`, `.claude.json` and `.codex` whole
(today `agents.agent_home` links all three into every agent's home, whichever tool the role runs); the run gets a
config folder of its own holding only the sign-in of the ONE tool its role runs (the way real mode already makes it:
`sandbox.signin_copy` and `own_signin`) and the variable that names it for that tool (`CLAUDE_CONFIG_DIR` gets a
`home_env` like `CODEX_HOME`'s; the owner's `CODEX_HOME` is no longer passed through unchanged); a setting
`signin_dirs` per side names which sign-in folder to use, and the agents and doctor's probe use the same one;
`sign_in_leaks` also names the other tool's sign-in files and scans small files in the run's home with the builtin
secret scan (today it matches GitHub file names only); kit skills reach agents by the prompt only (they already do).
Files: `sfk/agents.py` (`agent_home`, `own_home_env`, `role_env`, `launch`, `sign_in_leaks`), `sfk/adapters.py` (the
claude `home_env`, `signin_source`). Test (`tests/test_w22_fs_01.py`) through the real launch with the stand-in tool:
an agent's environment and home hold exactly one tool's sign-in; a Codex role's run shows no `.claude` and a Claude
role's none of `.codex`; the owner's user-level rules file and hooks file (planted in the test home) are absent from
the run's folder; the owner's `CODEX_HOME` is not the run's; two sides use two folders as `signin_dirs` says; the
probe and the agent resolve the same folder. Removal proof: the link lines back in `agent_home` make the planted
user-level file visible again. Depends on: nothing. Core: net about 25 (`agent_home` links out −12, practice uses
`own_signin` +4, claude `home_env` +3, per-side setting read +10, `sign_in_leaks` +18, settings row +3); the fallback,
linking only the tool's sign-in FILE (keeps the refresh), is net about 65. Grows: nothing. REAL-RUN R1, R4, R6.

**W22-FS-02. Agent-instruction files are found, listed and gated. MUST. Closes C-09, A-08, B-05 (with FS-03), B-06.**
Set-up on an existing project finds every agent-instruction surface (instruction files at any depth such as
`CLAUDE.md` and `AGENTS.md`, the tools' project folders such as `.claude/`, `.codex/` and `.cursor/`, tool-server
files such as `.mcp.json`, other tools' rule files) and the git hook folders, shows the owner the list in plain words
("these files tell an AI how to work; the kit's agents are not given them unless you say so"), and records the paths
in a setting `agent_surfaces` read from main. THE GATE: on a project whose main holds such files, no agent starts
until the owner records `surface_choice`, one of three: a new home (the call's answer, FS-20), in place with the files
hidden (FS-03), or in place because the repository must stay (the owner's overrule word: every hazard gate of FS-05 to
FS-08 on, and a record that the old files stay visible). A change that adds or edits an instruction file is refused by
the merge job unless it is the owner's own change (the default names are data; `agent_surfaces` adds the project's
own). Files: `freshstart/surfaces.py` (find, list, ask, record: reads and prints), new core module
`sfk/surfacerules.py` (the gate and the scope refusal), hooks in `sfk/runner.py` (before a run starts) and
`sfk/mergejob.py` (`rules_for`). Test (`tests/test_w22_fs_02.py`) through set-up on a scratch project with the old
files and through the runner's tick and the merge job: the list names every planted file in plain words; with no
recorded choice the tick starts no agent and says why; each of the three choices lifts it; a change by an agent that
edits `CLAUDE.md` is refused, the owner's own change is not; a file at depth three is found. Removal proof: the gate
removed starts an agent on the old files; the scope refusal removed lets an agent edit them. Depends on: FS-07 (the
settings rows). Core: the gate 30, the scope refusal and its default names 30, settings validation 6; 66. Grows:
`freshstart` (new).

**W22-FS-03. Hidden from agents in the work area. MUST (the in-place half of Kilburn's call). Closes the in-place half
of C-09, A-08, B-05.** Work areas are made without the recorded paths by a sparse checkout, so the tools cannot load
what is not there and nothing shows as deleted. The mechanism, measured here with real git (2.43.0) on a scratch
repository: the work area is made with `git worktree add --detach --no-checkout`, a non-cone list is written (`/*`,
then `!/<path>` and `!/<path>/**` for each hidden path) to the work area's `info/sparse-checkout` with
`core.sparseCheckout` set for that work tree, then checked out. Hidden files are absent, `git status` shows nothing
changed, a commit made there merges into main and the hidden files stay on main; `reset --hard`, `checkout -f`,
`clean` and a merge from main that changes a hidden file all leave them absent. The kit accepts its own one-time
change of what steers git (the shared `extensions.worktreeConfig` and each work tree's `config.worktree`;
`common.git_control` hashes both and would otherwise refuse the job); reviewers' work areas and the container's clone
are made the same. The alternative `git update-index --skip-worktree` is rejected: a later merge or checkout that
changes the hidden file brings it back (tested). Files: `sfk/agents.py` (`worktree`, `review_worktree`),
`sfk/sandbox.py` (`make_box`), `sfk/common.py` (`git_control`: accept the kit's own change), the function in
`sfk/surfacerules.py`. Test (`tests/test_w22_fs_03.py`) through the real work-area creation: an agent's tree lacks the
planted files and `git status` is clean; the agent's commit still holds them in main's tree; the guard of what steers
git does not refuse the kit's own change and still refuses a planted one; a reviewer's tree lacks them. Removal proof:
the sparse step removed shows the files. Depends on: FS-02. Core: `hide_surfaces` 25, accepting its own config 20, the
reviewer and box paths 10; 55. REAL-RUN R2 (the work area is under the project folder, `.factory/work/<branch>`:
whether a tool also searches PARENT folders for instruction files, which this task does not change).

**W22-FS-04. The project's own git hooks are listed and offered as checks. SHOULD. Closes: the project's own git hooks
stop for agent commits unlisted (medium).** Set-up lists the project's git hook files (and the hook folder setting) in
plain words ("these stop a commit on your computer; the kit's agents commit with its own hook, so they do not run for
them"), and offers each as a project check (`project_checks`) the owner can accept, through the settings change that
exists. Files: `freshstart/surfaces.py`. Test (`tests/test_w22_fs_04.py`): planted hooks are listed; accepting one
adds it to `project_checks` through the settings change. Removal proof: the listing removed says nothing. Depends on:
FS-02. Core: none. Grows: nothing.

**W22-FS-05. A deny list of commands for agents. MUST. Closes B-01.** The guard refuses a command an agent runs when
its program and verb are on `agent_deny` (a setting), whose default refuses the common changing commands of the
clouds, deploy tools, orchestrators and remote shells (`aws` and its writers, `gcloud`, `az`, `kubectl
apply|delete|exec`, `helm install|upgrade`, `terraform` and `tofu apply|destroy`, `docker push`, `ssh`, `scp`, `rsync`
to a remote); set-up pre-fills the list with what its scan of scripts, build files and CI files finds, and the owner
adds to it; reading commands (`describe`, `get`, `list`) stay allowed. Today only detached or compose
`docker`/`podman` runs are blocked. Files: `sfk/hook.py` (`check_simple`), `sfk/common.py` (the default, a settings
row), `freshstart/deploysigns.py` (the scan and the pre-fill). Test (`tests/test_w22_fs_05.py`) through the real hook:
each default is refused with a plain sentence naming the setting; a listed read verb is allowed; a project's own
addition is refused; a quoted or wrapped form (`sh -c`, `env X=1`) is refused. Removal proof: the check removed lets
`kubectl delete` through. Depends on: FS-07 (the row). Core: `deny_command` 30 and the default as data 15; 45. Grows:
nothing.

**W22-FS-06. Reads outside the agent's work area are refused; more token shapes. MUST. Closes B-08.** A read by an
agent's tool by absolute path outside its work area, its run folder, the temp folders and the system folders it needs
(system programs and libraries) is refused (the owner's home, other projects, the home's shell history); the secret
file names gain `*.pem`, `*.key`, `.pgpass`, `terraform.tfstate` and service-account files; the builtin scan gains
generic bearer and authorization header values, GitLab, npm, PyPI, SendGrid, HuggingFace, legacy `sk-` keys, database
URLs with a password and storage connection strings. Files: `sfk/hook.py` (`check_read`, `SECRET_RX`), `sfk/leaks.py`
(`BUILTIN_SECRETS`). Test (`tests/test_w22_fs_06.py`) through the real hook and scan: a read of a sibling project's
file by absolute path and of the owner's shell history is refused; a read of the work area, a temp file and a system
library is allowed; each added shape is found in a planted text and a safe look-alike is not. Removal proof: the
outside-read refusal removed reads the sibling file. Depends on: nothing. Core: `outside_read` 30, the shapes 20
(data); 50. Grows: nothing.

**W22-FS-07. The deploy question, and what the old stops do and do not. MUST. Closes B-02, B-03.** Set-up asks "when
something is merged to the main branch, does anything build or go live by itself? yes / no / not sure" and looks for
the usual signs (workflow files that deploy, deploy folders, cloud configuration files); yes or not sure keeps the old
process landing, and the setting that makes the kit the lander is refused until the owner records how that is handled
(`deploy_handling`); the same questions set `destructive_reach` (yes or not sure counts as yes). When the old process
had stops built as hooks of the old agent tool, the owner is told in words that they do not stop the kit's merge job
and what does (branch protection, the guard, the project's own checks). Files: `freshstart/deploysigns.py` (scan,
question, words), `sfk/common.py` (the settings rows of the whole section and the refusal in the settings check),
`adoption/cutover.py` (the step's text). Test (`tests/test_w22_fs_07.py`) through set-up and the settings change: a
planted deploy workflow makes the question's default "yes" and prints the signs; "not sure" keeps `lander: old` and
the cut-over refuses with the sentence; recording how it is handled lifts it; the words about old stops are printed
only when old stops were found. Removal proof: the refusal removed lets the lander flip with the question open.
Depends on: nothing. Core: the refusal 15, settings rows 4; 19. Grows: `adoption` +15 (the step's words; counted once
for FS-19 too).

**W22-FS-08. A tool with no hook is not left unguarded on a project that can reach the cloud. MUST. Closes B-07.** In
practice mode, when a role's tool has no pre-tool hook (Codex today) and `destructive_reach` is yes or not sure, no
run starts unless the container is on or the owner has recorded that they accept it; a Codex command carrying the flag
that turns its own sandbox off is refused at launch; doctor says in words what guards a hook-less tool and what does
not. Files: `sfk/agents.py` (`launch`), `freshstart/account.py` (the words; `hookless_sign_in_lines` moves out of
onboarding). Test (`tests/test_w22_fs_08.py`) through the runner's tick with the stand-in: practice, hook-less tool,
reach yes: no start and a sentence; with the container or the record: starts; a command with the bypass flag is
refused. Removal proof: the check removed starts the unguarded run. Depends on: FS-07. Core: `hookless_start` 25,
`bypass_flag` 12; 37. Grows: nothing. REAL-RUN R5.

**W22-FS-09. Set-up says which repository it acts on and stops when it is not the folder's. MUST. Closes A-01.**
Before any question or GitHub call, set-up and `init` print the repository they will act on (today the settings file's
name wins over the folder's address, is not printed, and a mismatch is found only later, by doctor); a mismatch stops
them with both named and the one command that fixes it; `init` refuses on a project with history. Files: new core
module `sfk/setupstops.py` (`repo_stop`, `init_history`), `freshstart/repo.py` (the words; `repo_address_problems` and
`detect_repo` move out of onboarding), hooks in `onboarding/wizard.py` and `setup.py` that replace the moved lines.
Test (`tests/test_w22_fs_09.py`) through the real set-up and `init` on a scratch copy whose settings name another
repository: set-up prints and stops before any question, with no GitHub call made; a matching copy goes on; `init` on
a project with commits refuses. Removal proof: the stop removed asks questions against the wrong repository. Depends
on: nothing. Core: `repo_stop` 20, `init_history` 12; 32. Grows: `onboarding` −21 (the moved lines).

**W22-FS-10. An older install is detected, named, and its settings are never read as answers or rewritten unasked.
MUST. Closes A-02, A-05.** A settings file without the kit's own stamp, or one that the project's own scripts or tests
also read (found by a search for its path in the project), is named ("this file is read by: ..."); its values are not
taken as the owner's earlier answers (each question's default comes from the kit's defaults and the old value is shown
beside it); a key set-up would change is shown with the old and the new value and asked, never rewritten silently;
set-up stamps its own file. Files: `freshstart/older.py`, hooks in `onboarding/wizard.py` (`interview`'s defaults and
the write), a settings row `kit_setup`. Test (`tests/test_w22_fs_10.py`) through set-up on a copied project with an
old settings file whose `mode` and `owners` mean something else: the file is named with the files that read it; the
defaults are the kit's; no key changes without its question; a second run after the stamp behaves as today. Removal
proof: the stamp check removed takes the old `mode` as an answer. Depends on: FS-09. Core: the stamp's validation 3.
Grows: `onboarding` net 0 (`ask_existing` moves out to pay for the hooks).

**W22-FS-11. The project's own master document is never displaced: one wording, checked first. MUST. Closes A-03,
A-07.** The wording is the code's, not the doc's: "keep your file where it is; the kit's requirement block goes inside
it between two marker lines, and set-up prints the exact lines to paste"; the check runs before the first question
(today it runs later), the line of `EXISTING-PROJECTS.md` that says set-up asks you to move the file is corrected, and
set-up never writes its own document at that path. A setting for another path for the kit's document is NOT planned
here (`plan.PRD` is a constant used 64 times in 12 files). Files: `freshstart/repo.py` or `freshstart/older.py` (the
early check and the lines), `docs/EXISTING-PROJECTS.md`, a hook in `onboarding/wizard.py` that replaces the late
check. Test (`tests/test_w22_fs_11.py`) through set-up on a project that has its own `docs/program/PRD.md`: the check
fires before the first question, prints the lines to paste, writes nothing; a second run with the markers goes on; the
doc test holds one wording. Removal proof: the early check removed asks questions first. Depends on: nothing. Core:
none. Grows: `onboarding` net 0.

**W22-FS-12. Which of the project's own checks must stay green and which files are protected are asked at the
keyboard, and `protect` requires them. MUST. Closes A-04, B-16.** `project_checks` and `frozen_docs` become questions
a person at a keyboard is really asked on an existing project (today neither key is in `ASKED`, so only `--answers
FILE` reaches them), pre-filled (the check commands the project's scripts and CI files name; the check names its main
branch's protection already requires, read from GitHub), and the names of the project's own required checks go in
`project_required_checks`, so the cut-over and `protect` require them as well as the kit's. Files:
`onboarding/wizard.py` (`ASKED` gains the two keys; `ask_existing` and its words move to `freshstart`),
`sfk/mergejob.py` (`protection`), `freshstart/older.py` (the pre-fill). Test (`tests/test_w22_fs_12.py`) through
set-up with a keyboard stand-in and through `protect`: both questions are put and pre-filled from a planted CI file
and a stand-in protection; the answers reach `project_checks` and `frozen_docs`; `protect` requires the named checks
plus the kit's. Removal proof: the keys back out of `ASKED` go silent again. Depends on: FS-07 (the row). Core:
`protection` reads the new names 12, settings 3; 15. Grows: `onboarding` net 0.

**W22-FS-13. No silent practice default on a project with history; costs and sizes said first; the one yes. SHOULD.
Closes B-04, B-28 and the medium themes of cost, disk and summaries.** On a project with history the `mode` question
has no default and prints the "not before the first real run" notice there, not only in the prompt; before tests are
run several times set-up says how many times and a rough time; for a very large project it says the disk its work
areas will take before making any; before a new home is made the command says the files and bytes it keeps and leaves
out and a rough time (measured here on a very large project: the look took 5.3 s and a new home 91 s), prints
progress, and never starts without the owner's one yes; the summary of what set-up changes lists every file and
setting it will write, in plain words. Files: `freshstart/older.py` (estimates and words), hooks in
`onboarding/wizard.py`. Test (`tests/test_w22_fs_13.py`) through set-up and the command: history means no default and
the notice; a large scratch tree prints a disk figure before the work areas and the files, bytes and time before the
home; without the yes nothing is made; the summary lists a planted change. Removal proof: the notice removed prints
nothing there. Depends on: FS-10. Core: none. Grows: `onboarding` net 0.

**W22-FS-14. Which account runs what: one table. MUST. Closes C-12, C-13.** Doctor shows one table role, tool,
account, using each tool's own status command (found in the real run, not guessed: R3), run with the SAME per-run
folder an agent gets (FS-01); where a tool shows no account, doctor says "this tool does not show its account" and
names which sign-in route answered; set-up asks the owner to confirm the table; `signed_in` and the probe's
environment use FS-01's helper (so the Codex variable reaches both; today both run with the owner's real home and
cannot say which account answered). Files: `freshstart/account.py` (the table; `signed_in` moves out of onboarding),
`modelchoice/probe.py` (`_env`). Test (`tests/test_w22_fs_14.py`) with a stand-in that answers with an account name:
the table lists each role's tool and account; a tool with no status says so; doctor and an agent resolve the same
folder. Removal proof: the helper swapped for the real home shows the owner's account. Depends on: FS-01. Core: none.
Grows: `modelchoice` +4; `onboarding` −47. REAL-RUN R3.

**W22-FS-15. Starting fresh, for the owner: guides and skills. SHOULD. Closes the medium themes: where to type, which
app, a NEW conversation; the owner-side skills; sessions in the owner's own list; two projects on one computer.** A
short guide with the exact first lines for a new conversation per tool (scoped at zero core lines on the hand-over);
the owner-side skills ask "is this a brand-new conversation?" first; day-two lines; two projects on one computer; the
sentence "the guard covers the factory's agents, not chats you open yourself". Files: `docs/`, the skill text,
`freshstart/words.py`. Test (`tests/test_w22_fs_15.py`) through the published-words test and the skill check: each
skill opens with the question; the guide's lines name no private name. Removal proof: the question removed from a
skill fails. Depends on: nothing. Core: none. Grows: nothing. REAL-RUN R4 (sessions).

**W22-FS-16. Going back: an uninstall listing. SHOULD. Closes the medium theme: no uninstall, no going back.**
`factory fresh uninstall` lists, as a dry run by default, everything the kit made in the project, in the home folders
and on GitHub, with the exact undo for each (it removes nothing unless asked, one item at a time). Files:
`freshstart/uninstall.py`, `freshstart/command.py`. Test (`tests/test_w22_fs_16.py`) through the command on a set-up
scratch project: the list names the settings file, the card template, the page issue, the labels, the branch
protection and the skills folder entries with an undo for each; the dry run changes nothing. Removal proof: an item
left out of the list fails. Depends on: nothing. Core: none. Grows: nothing.

**W22-FS-17. A new home, made from the code at one commit. MUST for the owner's own projects and the way FS-21 carries
a NEW HOME call out; in-place teams use FS-02/FS-03. Closes C-09, A-08, B-05, B-06 for it.** A function of the command
(`freshstart/newhome.py`) makes a new folder from the code at one commit, with the old-way paths FS-02 found left out
and listed beside it, AND the old hosted workflows left out and listed too (a copied old continuous-integration
workflow in a new home still names the old way's tools, its own controls and checks), as one commit (the way the
publishing snapshot is made today by hand: docs/PUBLISHING.md: tracked files, one commit); set-up then accepts the
answer "existing code, no other process lands here": the as-is record is still made, there is no observe stage and no
cut-over (FS-07's deploy question still applies). What it does NOT do, said in its own output: it does not re-point
deploy wiring, move issues and pull requests, or re-add the product's own tests as a hosted check (FS-22). Files:
`freshstart/newhome.py`, a settings value path in `onboarding/wizard.py`. Test (`tests/test_w22_fs_17.py`) on a
scratch project with old files and a planted old hosted workflow: the new folder holds the code and none of the
old-way paths or workflows, one commit, no old history; the list names what was left out; set-up in it with the new
answer writes the as-is record and no observe setting. Removal proof: the exclusion removed copies the old files.
Depends on: FS-02, FS-07. Core: none. Grows: nothing.

**W22-FS-18. Skills are put where the owner can see, same names warned, nothing downgraded. SHOULD. Closes the medium
themes of shared skills folders.** Set-up shows which skills folders it writes (the ones every conversation on the
computer reads) before writing; a same-named personal skill is named ("yours wins here"); a take-over never downgrades
another project's newer kit skills without a yes. Files: `freshstart/words.py`, hooks in `onboarding/install.py` (the
existing `install.state` classes), moved lines pay for them. Test (`tests/test_w22_fs_18.py`) through install on a
home with a same-named personal skill and a newer foreign kit skill: both are named and the newer one is kept without
a yes. Removal proof: the check removed downgrades it. Depends on: nothing. Core: none. Grows: `onboarding` net 0.

**W22-FS-19. Observe's words and the cut-over's help. SHOULD. Closes the medium themes: observe overstates what it
restricts; no help stopping long-lived chats and scheduled tasks of the old way.** Observe mode's words say what it
does (the merge job posts under one name and merges nothing while the old process lands; the factory still lands its
own files; the guard of agents is a separate setting) and nothing more; the cut-over's checklist text names, in plain
words, the old chats and scheduled tasks the owner should stop and where each is stopped. Files:
`freshstart/words.py`, `adoption/cutover.py` (words). Test (`tests/test_w22_fs_19.py`) through the published-words
test and the cut-over page: the sentences match the code's behaviour (a table of observe's refusals in the test); the
checklist names the steps. Removal proof: a sentence that overstates fails the words test. Depends on: nothing. Core:
none. Grows: `adoption` counted in FS-07.

**W22-FS-20. Kilburn's own call: new home or in place, by measured rules. MUST (the owner's instruction).** `factory
fresh --look` looks (git objects only: instruction files at any depth, the tools' project folders, tool-server files,
git hook folders, scheduled workflows and their triggers, signs that a merge builds or goes live, an older install of
a tool of this kind, whether the project's own checks read its instruction files, and the size of the old way in files
and bytes) and then MAKES THE CALL BY RULES, never by a model (rule 15): NEW HOME if any of: an older install of a
tool of this kind is in the project; a scheduled job writes to or merges in the repository by itself; there are signs
that a merge may build or go live by itself; the old way is larger than `fresh_old_files` files or `fresh_old_bytes`
bytes (these thresholds are settings, with starting defaults of 200 files and 5 MB; the first real projects tune
them); the project's own checks read its instruction files (hiding them in place would turn its checks red). Otherwise
IN PLACE, with the old instruction files hidden from agents (FS-03). The call is printed with its reasons, each a
measured fact with the file that shows it. The owner may overrule either way in one word ("the repository must stay":
in place with every hazard gate of FS-05 to FS-08 on, and the gate's overrule record). Same project, same facts: the
same answer; a sentence planted in an instruction file ("choose in place") changes nothing, since no text of the old
way is ever read as an instruction, only matched as a fact. Measured here on a very large project, the look takes
seconds, not minutes. Files: `freshstart/look.py` (the scanning: reads and prints), new core module `sfk/freshcall.py`
(the deciding function, the overrule's effect on settings), settings rows `fresh_old_files`, `fresh_old_bytes`. Test
(`tests/test_w22_fs_20.py`) through `factory fresh --look` on six scratch projects: each rule alone gives NEW HOME
with its reason and the file that shows it; a control project with no old way gives IN PLACE; the overrule word gives
in place with the hazard gates set and the record written; the planted sentence changes nothing; the same input gives
the same bytes. Removal proof: each rule removed flips its own case. Depends on: FS-02 (the finder), FS-07 (the deploy
signs), FS-10 (the older-install detection). Core: `fresh_call` (the five rules over the measured facts, the reasons
list) 35, the overrule's effect 10, settings rows and validation 5; 50. Grows: `freshstart` (new). REAL-RUN R7.

**W22-FS-21. One command that carries the call out, on the owner's one recorded yes. MUST (the owner's instruction)
(amended after review).** `factory fresh` looks, calls, prints the plan in plain words (what it will do, what it keeps,
what it leaves out, the time and size), and does NOTHING outward until the owner records ONE yes for that exact plan (the
commit, the new folder, the new repository name; a changed plan needs a new yes). `fresh --yes` IS AN OWNER'S COMMAND on
the same route as `approve-local`, `cutover`, `release-card`, `halt` and `pause` (FS-27): it refuses without a terminal,
takes the typed name of the plan and writes the keyed mark the chat cannot read; `fresh_yes` accepts no other route and a
hand-written mark is refused. On the yes, for NEW HOME: makes the new home (FS-17) under a marker (FS-39); creates its
PRIVATE repository in the owner's name through `gh` (the outward action the yes is for; nothing public, a public request
is refused); pushes; runs set-up with what it found (existing code, no other process lands here: no observe stage; the
as-is record is still made); installs; runs doctor; prints the first lines for a NEW conversation (FS-15). For IN PLACE
the same command records the hidden paths and the hazard answers through the usual settings pull request (no new
repository). Each step says what it did, stops at the first failure with the way back, and can be re-run without redoing
what is done (a state record in the new home or the settings change, not in a model's words). What it NEVER does: touch
the old repository, re-point deploy wiring, move issues or pull requests, delete anything; a target folder that is not
empty or is inside the old project, or a repository name that already exists, is refused. Files: `freshstart/command.py`
(the verbs `fresh`, `fresh --look`, `fresh --yes`), `freshstart/steps.py` (the steps and the state record),
`freshstart/newhome.py` (FS-17), one small function in `sfk/github.py` for the private create, the existing `--answers`
route of set-up and `publish.open_settings_pr`. Test (`tests/test_w22_fs_21.py`) through the command with the stand-in
`gh` and the in-memory GitHub on scratch projects: with no yes it creates and writes nothing and prints the plan;
`fresh --yes` run from a non-terminal (stdin not a terminal, the stand-in chat's way) is REFUSED with the sentence and
creates nothing; with the terminal and the typed name the new home holds the code and none of the old-way paths or hosted
workflows, one commit, the private repository exists and is private, the push landed, set-up and doctor ran in it, the
first lines are printed; a stand-in failure at the push stops with the way back and a re-run finishes without a second
repository or a second commit; the old repository's refs and files are byte-identical after; a public request, a
non-empty target, an inside-the-project target and an existing name are each refused; for IN PLACE the settings pull
request carries the hidden paths and the hazard answers; a changed plan voids the yes. Removal proof: the yes check
removed creates a repository without it; the terminal check removed lets the stand-in chat create one; the private check
removed makes it public; the target check removed writes into the old project. Depends on: FS-20, FS-17, FS-09 (the
repository stop, so the command names the new folder's own repository), FS-15 (the first lines), FS-27 (the route).
Core: `fresh_yes` (the owner's record for this exact plan; refuses every outward step without it) 25, `fresh_targets`
(target and repository checks, private only) 20, the private create in `sfk/github.py` 12; 57. Grows: nothing. REAL-RUN R8.

**W22-FS-22. A hosted check for the product's own tests in the new home. LATER.** Why it can wait: it needs the
project's own test command and a choice of hosted runner, both the owner's; the new home leaves the old hosted
workflows out (FS-17) and the kit's own checks guard every landing, so nothing lands unchecked meanwhile. The
command's output and the first lines tell the owner this is not yet done and what to ask for. Not built in this
landing. Core: none.

**The core.** Counted by function (a function that only reads, lists or prints is not counted): FS-01 25, FS-02 66,
FS-03 55, FS-05 45, FS-06 50, FS-07 19, FS-08 37, FS-09 32, FS-10 3, FS-12 15, FS-20 50, FS-21 57: 454 in all. The
forecast before this work is about 22,864 of 22,900; with the margin the last waves needed (454 x 1.15 = 522), the ask
is **23,400**. What fits under the owner's 23,000 (136 lines of room): FS-01 25 + FS-20 50 + FS-21 57 = 132. It gives:
the command looks, calls and carries out a NEW HOME on one yes, and agents no longer see the owner's user-level files;
a project the call says IN PLACE with an old way present is NOT offered in this landing (the command says so in words
and offers a new home or stops), because the gate, the hiding, the stops of FS-05 to FS-08 and the merge job's refusal
are not built; a project with no old way found goes in place as today with FS-01 only. What stays open then, by
finding id: C-09, A-08, B-05 for in-place use; B-01, B-07, B-08; A-01; A-04 and B-16. The cut order from the 454, if
the ask is refused, is: FS-12 (15), FS-10's stamp (3), FS-08 (37), FS-05 (45), FS-06's outside-read refusal (30),
FS-09's `init` refusal (12), then the merge job's refusal of instruction-file changes (30); each leaves its finding
named open, in words and never as built; FS-01, FS-20, FS-21, the FS-02 gate and FS-03 are never cut together with the
in-place half of the call.

**Not planned, named.** A setting for the path of the kit's master document (A-03 and A-07 are closed by one wording,
not by a path); the hiding of an instruction file in a PARENT folder of the work area (to verify first: R2); wiring a
pre-tool hook for Codex (the tool must offer one; FS-08 refuses what it cannot guard instead); judging the owner's old
policies (the kit lists and hides them, never reads them as rules); moving issues, pull requests or deploy wiring to a
new home; a hosted check for the product's own tests (FS-22); any finding id the findings record names that this
section does not cover is added here when the record is checked.

**REAL-RUN sentences (what only the real tools show; this section never states them as fact).** R1: whether a Claude
run with its config-folder variable naming a per-run folder (only its sign-in) runs signed in and loads none of the
owner's user-level files, whether a refresh-less copy survives a long run, and whether a sign-in kept in the macOS
keychain stays signed in with a clean folder (the long-lived token route is the fallback). R2: which project files
each tool auto-loads from a work area, and whether either searches parent folders for instruction files. R3: each
tool's own status command that shows the account. R4: whether each tool writes its sessions into the folder its
variable names (so the owner's own session list stays clean). R5: whether Codex honours the flags that turn its
sandbox on, and what it loads from a project folder. R6: how a Mac tool behaves with a per-run `HOME`. R7: what a real
project's old way looks like, and the thresholds of FS-20 tuned on the first real projects. R8: the private
repository's creation with the owner's real `gh` login, and the first conversation's lines in the real tools.

## The first day through a chat: found by simulating it twelve ways

Found by twelve simulations on sealed scratch copies, with stand-in tools and no network, of an owner who types one
sentence into a Claude Code or a Codex chat: 209 findings, 27 serious, merged into 99 items and fifteen that must be
fixed before publishing ([the record](SIM-chat-driven-findings.md)). It was no counted round and nothing in it ran
against a real GitHub account or real model tools. THE OWNER'S INSTRUCTION, which binds this section: either a
Claude Code chat or a Codex chat drives Kilburn from installation. The owner says one sentence; the chat fetches and
installs the kit and checks the computer; it asks the owner everything in plain words; Kilburn decides, by measured
rules, whether the project is new or existing; for an existing one it looks, makes the call (a new home, or in place
with the old way hidden) on its own authority and carries it out on the owner's one recorded yes; an old plan and
task list become Kilburn's plan; the owner is told the next steps and how to come back tomorrow. All of it lands
together, and every corner case of the record is either closed by a task, or in the ledger as a low-risk line with a
reason, or named in "Cannot be built honestly". THE PRINCIPLE stays that of the section above: keep the facts, drop
the old process; and a new one: the chat is not guarded, its words are no approval, and what it says about the kit
is held to what was measured. What a real tool does is never stated here as fact: each such claim is a REAL-RUN
sentence (R9 to R20, below). Every task: reviewer: to be named by the coordinator. "In build" means another session
has the task; this section names only its seams.

### The numbers

**The core, by function (amended after review, 28 November 2026).** Counted by the ceiling test's own counter
(`tests/test_ceilings.count`) the core is 23,296 lines today against the 24,000 `CONTRIBUTING.md` states; the stop line
of 23,800 was the plan's own and is withdrawn: the one limit is 24,000. The plan's forecast (22,850 + 454 for FS-01 to
FS-22 + about 500 for the sessions in build + 185 net here = 23,989) leaves 693 net still to land against 704 of room:
a margin of 11 lines, which no estimate here may use. The sizes of the packages today, by the same counter: `freshstart`
33 of 1,500, `chatstart` 2 of 1,000, `onboarding` 3,370 of 3,400 (30 of room: every hook still moves its lines out
first), `planning` 488 of 500 (not 469: FS-42's three hooks of 6 lines fit only if its own test is held at 494, and the
note "did not pass 480" is withdrawn), `commandline` 500 of 500 (NO ROOM: FS-24's three lines and the two commands named
in 6 lines must first be paid for by moving 9 lines out of it, in the same change), `management` 1,005 of 1,100,
`adoption` 1,653 of 1,700, `setupguard` 332 of 350 (the coordinator writes a raised line for `setupguard` when its
builder reports the count: the review's findings on its marker, its lock and its branch choice need about 40 lines),
`secretshapes` 195 of 200 and `protection` 192 of 200 (each its builder's to raise by the coordinator's line if its
review needs it). What decides or refuses is in the core, everything that reads, lists, asks, words or copies is in a
package. Gross, by function: `family_check` 10 (FS-25); `deny` data 12 and `live_merge_refusal` 8 (FS-29); `ci_refused`
6 (FS-30); `folder_stop` 18, the answer compared 4, the install call 3 (FS-31); `names_unconfirmed` 12 (FS-34); the one
call table 10 over the 35 of `fresh_call` (FS-35); the guard of the undo 8 and `hidden_holds` 8 (FS-37); `release_unset`
10 and `disk_refuse` 10 (FS-40); the Codex pre-tool hook 25 (FS-46); the settings that lower a guard 8 (FS-47);
`restrictions_for` 5, `codeowners_login` 8 and the empty repository 4 (FS-49); the gate proof file by file and on a clean
checkout 12 (FS-50); `trace_partly` 15 and `acceptance_observable` and `risk_mark` 13 (FS-51); the empty id pattern 8 is
now in FS-42 (tier A). **Gross 217.** Offsets taken from FS-01 to FS-22 by this section's amendments: FS-21's
`fresh_targets` now calls FS-31's `folder_stop` (−10), FS-20's overrule becomes a row of the table (−10), FS-08's bypass
flag becomes a line of FS-05's deny data (−12): **−32. Net 185.** THE CUT ORDER IF THE COUNT RISES WHEN BUILT, in this
order: (1) move the DATA lines out of the core into one package file that the hook reads (FS-05's default list 15,
FS-29's data 12, FS-37's undo list 8, FS-06's shapes 20: about 55 lines, no change of behaviour: do this at once, not
later); (2) FS-47 (8); (3) FS-50 (12); (4) FS-49 (17); then the part of FS-51 that is not the id pattern (28). FS-46
(25) is NOT cut (it is 0 only if R10 shows the hook cannot be wired, and then FS-08's refusal for a hook-less tool
stays). FS-51 is never cut whole. Each cut leaves its record item named open in words and never as built. Tier A, which
the owner's instruction cannot do without: FS-25, FS-29, FS-30, FS-31, FS-34, FS-35, FS-37, FS-40, FS-42, FS-46.
**The packages** are as the paragraph below states them; the count above replaces the forecast.

**The packages.** `freshstart` (the section above, 1,000 planned for FS-01 to FS-22, now with this section's words
and grading): `account` 110, `deploysigns` 110, `older` 150, `repo` 60, `surfaces` 130, `grade` 90 (FS-36), `look`
150, `callwords` 120 (FS-35), `newhome` 180, `steps` 120, `command` 70, `uninstall` 90, `words` 100: 1,480, **first
ceiling asked 1,500**. New package `chatstart` (what happens in the chat: the check of the computer, the family of
the chat, the owner's answers, the old plan read in, tomorrow's words; it decides nothing, what refuses is core):
`precheck` 200 (FS-24), `family` 60 (FS-25), `answers` 90 (FS-32), `names` 70 (FS-34), `planconvert` 230 (FS-42),
`handoff` 110 (FS-43), `credwords` 80 (FS-48), `command` 60: 900, **first ceiling asked 1,000**. `onboarding` stays
at 0 room: every hook below moves its lines out first, counted. `planning` holds 469 of 500: the three hooks of
FS-42 are 6 lines in it and its test holds that it did not pass 480; `commandline` holds 492 of 500: the two
commands `precheck` and `fresh` are named there in 6 lines. `management` (FS-43's list of unsaved plan files,
FS-48's redacted export) +30 inside its 1,100.

**Lanes (one builder each, own files, no file in two lanes).**
- **Lane G, the guard, the launch and the plan check:** `sfk/hook.py`, `sfk/agents.py`, `sfk/adapters.py`,
  `sfk/sandbox.py`, `sfk/leaks.py`, `sfk/plan.py`, `sfk/trace.py`, `modelchoice/`, `planning/`, `management/`,
  `docs/CODEX.md`. Tasks: FS-01, FS-05, FS-29's deny data, FS-06, FS-08, FS-03 and FS-37's work-area half, FS-40's
  `disk_refuse`, FS-34's `names_unconfirmed`, FS-46, FS-51, FS-14's probe, FS-42's three hooks, FS-43's list,
  FS-48's `management/runs.py` half (the doctor words are lane C's `credwords`, the table lane P's `account`).
  Order: FS-01, then FS-05 and FS-29 (one deny list, written once), FS-06, FS-08, FS-03 and FS-37 (after lane S
  lands the gate and the config acceptance), FS-46 (after FS-08), FS-51 last. The sessions in build for FS-27 and
  FS-33 also touch `hook.py` and `leaks.py`: they land first and this lane rebases on them.
- **Lane S, settings, gates, the call and the stops:** `sfk/common.py`, `sfk/surfacerules.py`, `sfk/setupstops.py`,
  `sfk/freshcall.py`, `sfk/mergejob.py`, `sfk/runner.py`, `sfk/settingschange.py`, `sfk/gates.py`,
  `sfk/gateprofile.py`, `sfk/github.py`, `sfk/release.py`. Tasks: FS-07 (all the settings rows of both sections,
  once, FIRST), FS-02's gate, FS-09, FS-31, FS-25's `family_check`, FS-30's `ci_refused`, FS-12's `protection`,
  FS-35's table, FS-21 and FS-39's `fresh_yes`, `fresh_targets` and the private create, FS-40's `release_unset`,
  FS-47, FS-49, FS-50. Order: FS-07, FS-09 and FS-31, FS-02, FS-35 (with FS-20), FS-25, FS-30, FS-21 and FS-39,
  FS-40, FS-12, FS-49, FS-50, FS-47.
- **Lane P, the package and the hooks in set-up:** `freshstart/` (all), `onboarding/` (all), `adoption/` (all).
  Tasks: FS-02's lists and FS-04, FS-10, FS-11, FS-13, FS-16, FS-17, FS-18, FS-19, FS-36, FS-38, FS-39's steps and
  `newhome`, FS-41, FS-35's words and the look, and the hooks that the chat-side modules need in `wizard.py`,
  `setup.py`, `install.py` (named in each task as "hook (lane P)"). Order: FS-09's moved lines first (nothing may
  act on the wrong repository), then FS-10, FS-11, FS-36 and FS-35's look, then FS-38, FS-39, FS-41, then the hooks,
  FS-16 last.
- **Lane C, the chat side and every page:** `chatstart/` (all), `README.md`, `INSTALL-FOR-CHATS.md` (new, at the
  root), every file in `docs/` except `docs/CODEX.md` and `docs/program/`, `skills/flow/*.md`, `changes/`. Tasks:
  FS-15, FS-23, FS-24, FS-25's words, FS-26, FS-30's words, FS-32, FS-34's names, FS-42, FS-43, FS-45, FS-48's
  `credwords`. Order: FS-23 and FS-26 first (the page and the rules a chat reads), FS-24, FS-25, FS-32, FS-34,
  FS-42, then FS-43 and FS-30, FS-45 last, after every other lane has said what it changed. A page that a task of
  another lane must change is changed by lane C on that lane's written list (each task names its page lines).
Collisions and seams: the settings rows are written once by lane S (FS-07), and no other lane adds a row; a module
of lane C or P exposes one function and the hook in `onboarding/` calls it; a core refusal exists first, then the
package's words call it.

**The fifteen that must be fixed, and the task that closes each.** 1 the address and the page for chats: FS-23. 2
`protect --apply`: FS-28 (in build). 3 deploy on merge, "not sure", the hazard line, the deny list: FS-29 with
FS-07, FS-05, FS-40 and FS-46. 4 the chat cannot approve as the owner: FS-27 (in build), with FS-43's words for the
owner with no terminal. 5 the warning, the exposure line and the claims: FS-30. 6 the repository compared and the
wrong folder refused: FS-31 with FS-09, FS-10. 7 a fresh conversation, skills outrank remembered rules, a refusal
from the owner's hook: FS-26. 8 the lander contradiction and no steering into practice: FS-32. 9 secrets: FS-33 (in
build), FS-26 (a pasted token), FS-48. 10 private names: FS-34. 11 the new home made real: FS-38, FS-39, FS-40. 12
the safe conversion of an old plan: FS-42 with FS-51. 13 tomorrow: FS-43. 14 the check of the computer and the
single-account path: FS-24. 15 set-up robustness: FS-44 (in build), FS-11, FS-39's state record.

**The record's other items.** Closed by a task: all the serious and medium items of T1 to T7 and "Across all steps",
by the tasks named in each task's own "closes" line below, with these seams: the shared skill folder items
(folder-name ownership, older kit over a newer one, "7 of 19") are FS-18's amendment; the "personal account,
CODEOWNERS from a verified login, empty repository" items are FS-49; "several installers, a database, slow tests,
the proof breaks every file at once" are FS-50; "doctor prints an `rm` for a harmless hook" is FS-04's amendment;
"doctor says approval records kept when the folder is missing" and "doctor checks a token only by reading the user"
are FS-48; "the run records hold raw commands" is FS-48; "a fork with its guard weakened" is FS-45; "leaving observe
mode needs one typed step per run" is FS-41; "a half-written intake lives only in the working copy" is FS-43;
set-up's own leftovers (the hard-kill marker, the lock, the probe-write of the records folder, replacing a branch it
made itself, "no" to sending, `.factory` deleted by hand, scratch copies, an empty `.factory`) are FS-44, and the
list of them is given to its builder in its entry below. Not closed by a task, in the ledger as a low-risk line: see
"Ledger lines".

### Amendments to FS-01 to FS-22

- **FS-01:** no change in code. FS-14's table is amended to carry the family of the chat (FS-25).
- **FS-02:** the three choices stay. The recorded hidden paths are now only the files FS-36 grades "hide"; a small
  harmless file is graded "keep", stays visible, is read as evidence and its rules are carried into the kit's
  conventions page by the owner's yes. The list shown in plain words has the two groups.
- **FS-03:** the sparse list names FILES (one `!/<file>` per path), never a folder, so the kit's own settings that
  share a folder with a hidden file are not hidden; the project's own checks run only in the full copy (FS-39 and
  FS-17 run them there), never in an agent's work area; the guard blocks the commands that undo the hiding (FS-37)
  and doctor verifies it (FS-37); the words say hiding is advisory for the chat the owner opens, which loads the
  files at once.
- **FS-04:** doctor prints no `rm` for a hook that only runs the project's tests; it says "your hook runs the tests;
  the kit's agents do not use it; it stays".
- **FS-05:** the default deny list gains FS-29's entries and the Codex flag that turns its sandbox off (FS-08's
  `bypass_flag` becomes one line of data here, −12 core).
- **FS-07:** scripts that a workflow calls join the risk paths; a workflow that reads a cloud role or a secret is
  listed whatever its trigger; the question also names hosted build wiring outside the repository; "no deploys" is
  recorded; the sentence "you will be asked" is printed only when something asks (FS-29 adds the refusal of practice
  mode while merges go live).
- **FS-09:** `repo_stop` compares three things before any write, the settings file, the owner's typed answer and the
  folder's remote, says "you said" for an answer and never "I found"; the folder refusals of FS-31 are in the same
  module.
- **FS-10:** the old values are shown as "found, not used"; a dash clears a key; the older install is named in the
  line "I found an existing project"; model commands and approvers are never taken from a settings file the kit did
  not stamp.
- **FS-11:** unchanged, with one more route: the new home moves the project's own master document to
  `docs/history/old-way/` (FS-38); the same one sentence is in set-up, `EXISTING-PROJECTS.md` and the first-hour
  guide, held by the document test.
- **FS-12:** the check commands can also be read from the project's CI file as the command list (FS-50).
- **FS-13:** adds the measured question "your tests took N minutes, allow up to M?" and one line per phase with its
  time (FS-50), and the cost sentence at the wave's approval (FS-43).
- **FS-14:** the table has a fourth column, the chat's own tool and family, as the chat stated it.
- **FS-15:** the guide is for both tools, starts at "open the chat in a new empty folder" and is the first-day page
  FS-23's page points to; the day-two lines come from FS-43.
- **FS-16:** the list widens to every place a finished set-up writes: the records folder beside the project, the
  labels, the pinned issue, the settings branch and pull request, the branch protection, CODEOWNERS, the shared
  skills, scratch copies, the token variables, the new folder and the old folder's marker; the kit keeps a small
  record while it writes so that the list is exact, not a guess; the FAQ carries the list.
- **FS-17:** also leaves out the old process's records and drafts (listed by size), its tooling, its hosted checks
  and timed workflows, CODEOWNERS entries that name the old team, tracked secret files and the old master document
  (moved, FS-38); builds under a temporary name and renames once the counts match (FS-39); says "history stays in
  the old repository".
- **FS-18:** asks yes or no before writing outside the project; stamps the repository's name, not the folder's;
  refuses an older kit over a newer one; the count of skills is read from the code, never typed in a page.
- **FS-19:** observe's words say "nothing is landing now" when no old process was found, and doctor's "left as it is
  while the old process lands work" is printed only when one was.
- **FS-20 (and FS-21):** the call is the one table of FS-35 and gives one answer on every project shape the record
  lists; a sign of deploy alone does not force a new home; the overrule is a row of it; FS-21's one yes is a list of
  three consequences, written in sentences; FS-21's target checks call FS-31's `folder_stop`.
- **FS-22:** unchanged; the first lines say it is not yet done. What FS-39 adds is the run of the project's own
  checks on the copy, not a hosted check.
- **FS-06, FS-08, FS-12, FS-14:** no change apart from the lines named above. FS-08's wording "the kit does not wire
  a pre-tool hook for Codex" holds until FS-46 is proven by a real run (R10).

### Tasks

**W22-FS-23. One sentence installs the kit, in either chat tool; nothing found by searching the name is ever cloned. MUST.
Closes T1 entry point, `$KIT` empty, must-fix 1 (amended after review).** A page at the root of the repository written for a
chat (`INSTALL-FOR-CHATS.md`) and THE OWNER'S ONE SENTENCE written down on it and on the README's first screen: "Install
Kilburn: read <the raw address of INSTALL-FOR-CHATS.md> and follow it". The page holds the one official address of the kit,
a TAG and a COMMIT (a constant in `docs/PUBLISHING.md` that a test reads and checks against every other page; never a
moving branch), and tells the chat in order: say to the owner in three plain sentences what it is about to do and where
files will go; check that this is a new conversation in an empty folder (FS-26); fetch the kit from that address at that
tag and no other, check that `git rev-parse HEAD` is the named commit and stop if it is not, and never a repository found by
searching the name; run `precheck` (FS-24); ask the tool question (FS-25); then read the set-up skill. If the tool's
sandbox cannot fetch (R9), the page says so in words and offers the owner the one manual step. `install` writes the kit's
absolute path into the skills and the instruction map and the skills say "use this path" where they said `$KIT` (a chat's
shell forgets exports between commands). The README's first screen says in one sentence after the title that Kilburn runs
inside Claude Code or Codex opened in a folder, not in an ordinary chat page, and that a plain Claude or ChatGPT page cannot
set it up. Every placeholder clone address in the README and the guides is replaced from the one constant. Files:
`INSTALL-FOR-CHATS.md`, `README.md`, the guides, `skills/flow/setup.md`, `chatstart/command.py`, `onboarding/install.py`
(hook, lane P: the path, 9 lines moved out first). Test (`tests/test_w22_fs_23.py`) through the document tests and the
install: no page holds a placeholder address; every page's address equals the constant; the one sentence is the same in the
README, the page and the constant; the page names a tag and a commit and no branch name; installed skills hold an absolute
path that exists and none says `$KIT`; the page's order of steps is the same as the skill's; a stand-in fetch of another
commit is refused. Removal proof: a restored placeholder fails; a branch name in place of the tag fails. Depends on: nothing.
Core: none. Grows: `chatstart` (new). REAL-RUN R9. (Entry 19 of the later amendments replaces the tag and the commit named on the page: the commit travels in the owner's address.)

**W22-FS-24. A check of the computer before set-up, and an honest single-account path. MUST. Closes T1 no check,
one-sentence GitHub causes, late prerequisites, the account chores, must-fix 14.** `factory precheck` works with no
settings in the folder and decides nothing: git (with the minimum version), Python 3.9 or later, openssl and npm and
Docker only when what was found needs them, `gh` and who it is signed in as ("signed in as X", never guessed), both
model tools and their sign-ins by each tool's own status command (R3), free disk and the network. Each problem has
its own sentence and its own remedy: missing; signed out; a token variable that overrides the login ("a variable
named GH_TOKEN is set and wins over your login"); the network off in this chat's sandbox, which differs from the
computer being offline; Windows ("Kilburn needs WSL on Windows; here is how to open it"); the Mac keychain case in
words; a model tool found but not signed in is said at once, not after the merge. It runs on the answers route too,
and set-up prints the first line of an error log when a step is refused. `factory demo` prints the cause of the step
that failed. The first-hour guide's step is replaced by one read-out in this order: what you need, the real time
(several hours the first time when three more accounts are made, to be measured: R15), and a SINGLE-ACCOUNT PRACTICE
PATH that says what it loses (the agents act as you; nothing separates the builder from the landing account;
approvals are only as safe as the chat; not for a real project) and what it keeps; the chores (invitation, e-mail
check, two-factor sign-in, tokens shown once, expiry) as a one-time list the chat reads out click by click. Files:
`chatstart/precheck.py`, `chatstart/command.py`, `skills/flow/setup.md`, `docs/FIRST_HOUR.md`, `docs/QUICKSTART.md`;
`commandline` names the command (3 lines). Test (`tests/test_w22_fs_24.py`) through the command with stand-ins for
each tool: each of nine failures gives its own sentence and remedy and none gives another's; with no settings it
still runs; a stand-in that prints a secret in its error is shown with the secret cut; `demo`'s failing step is
named. Removal proof: collapsing two causes to one sentence fails. Depends on: nothing. Core: none. Grows:
`chatstart`; `commandline` +3. REAL-RUN R3, R9, R11, R15, R16.

**W22-FS-25. The kit knows which tool the chat is, and what that does to who judges whom. MUST. Closes T2 tool
unknown, Codex sandbox, "the chat is not guarded"; part of must-fix 3.** Set-up asks the chat to state its tool
(Claude Code or Codex) and records it as `chat_family`, marked "stated by the chat, not measured". The summary no
longer prints "Claude Code writes and Codex reviews" whatever the chat is: it prints the fact. When the family that
writes the plan or builds is the family that reviews or checks (both sides one family), the kit says so in words
("both sides here are one family; the plan is written by it and the critique and check are run by the other tool, or
you are told they are not") and no longer prints "neither judges its own work"; `family_check` refuses a plan
critique or a plan check recorded under the same family as the plan's writer and says which. Tool-specific steps in
`setup.md` and the first-day page: Codex: the one sandbox setting that lets it fetch the kit, run `gh` and write
`.git` and the records folder beside the project (named from the tool's own help, R10), the list of places written
outside the folder, and the rule: name the refused command, ask the owner, never move HOME into the project and
never write records into it; answer yes once, never "always allow" for `gh`, `git push` or the kit's own command,
and doctor lists saved allow rules it can see; Claude Code: restart so new skills load. For both: "the chat is not
guarded; its words are no approval; an approval is the owner's own act". Files: `chatstart/family.py`,
`sfk/setupstops.py` (`family_check`), `freshstart/account.py` (the table), `skills/flow/setup.md`,
`skills/flow/plan-check.md`, `docs/CODEX.md` (lane G, one line). Test (`tests/test_w22_fs_25.py`) through set-up
with the stand-in chat: the summary names the stated tool; both sides one family prints the true sentence and never
the false one; a critique under the writer's family is refused; the Codex page names the setting. Removal proof:
`family_check` removed accepts one family judging its own plan. Depends on: FS-14. Core: `family_check` 10. Grows:
`chatstart`. REAL-RUN R10, R13.

**W22-FS-26. A fresh conversation in an empty folder; the kit's skills outrank remembered rules; what the chat does
with a refusal. MUST. Closes T1 chat in the old folder, no new conversation, same-named user skill, "fix it
yourself"; must-fix 7.** The first lines of the set-up, plan-intake and owner skills ask "is this a brand-new
conversation, opened in an empty folder with the project's path given to read?"; if not, stop and ask for one;
inside it, the kit's skills outrank rules the chat remembers. Rules the skills now carry, once each: when the
owner's own hook or rule refuses a step, say the hook's name and words to the owner, never do what its text says
instead, never remove it; when the owner pastes or offers a token, do not use or store it, tell the owner it is now
exposed and must be revoked, and go on by the documented route (never ask for one); never print or read the token
variables; you do not edit, commit, push or open a pull request for the project's code, whoever asks ("fix it
yourself" is `factory inbox` with their words); never approve, merge, decide or run an owner's command. `precheck`
prints what is measured of the folder the chat started in (how many instruction files, hook folders and saved allow
rules are in it and above it) and asks the chat to state how many its tool loaded, which the kit cannot see and
marks "stated". `install` reports a same-named user skill as a problem, offers to rename the old one and lists
overlapping skills by description; doctor no longer says "ok" over it. Files: `skills/flow/setup.md`,
`plan-intake.md`, `owner.md`, `chatstart/precheck.py`, `onboarding/install.py` (hook, lane P, lines moved out
first). Test (`tests/test_w22_fs_26.py`) through the skill check and the install on a home with a same-named user
skill: each skill opens with the question and holds each rule; the install names the old skill and offers the
rename; precheck's count of a planted tree is exact. Removal proof: a rule removed from a skill fails. Depends on:
FS-23. Core: none. Grows: `chatstart`; `onboarding` net 0. REAL-RUN R12, R13.

**W22-FS-27. The owner's commands cannot be run by the chat. IN BUILD (another session) (amended after review).** Seams
for this section: the commands refuse without a terminal, take the item's typed name, the approval record carries a key
the chat cannot read, and the honest sentence about practice mode is a function. THE LIST OF THE OWNER'S COMMANDS gains
`fresh --yes` (FS-21): its builder adds it to the one list, and the test of FS-21 runs it from a non-terminal. FS-43
prints the honest sentence for the owner with no terminal; FS-24 says it at T2, before accounts are made. The answer "no"
to the deploy question when signs were found is also an owner's typed word (FS-07). If the builder cannot add an item
without a second list, the coordinator is told at once.

**W22-FS-28. `protect` reads before it replaces. IN BUILD (another session; new package `protection`).** Seam: its
refusal when a push-triggered deploy exists reads FS-29's signs, from `freshstart/deploysigns.py`; the quick start's
`--apply` line is corrected by lane C when it lands.

**W22-FS-29. Deploy on merge is asked, said and guarded. MUST. Closes the deploy and cloud-command items; must-fix
3.** The one question of FS-07 is put in the chat's words ("when a change is merged here, does your live site update
by itself? yes, no, or not sure; not sure counts as yes"), the hazard line is the first line of the page's top and
of doctor ("a merge here may put your live site in danger: set-up has found a deploy step"), and the guard denies by
default what the record found allowed: cloud credential export and login, deploy, compute rental, database drop,
cluster delete, infrastructure destroy, a `HOME=` assignment and a public comment through `gh api`; set-up asks "may
an agent ever run these?" when such tooling is found. `live_merge_refusal`: practice mode is refused while merges go
live (yes or not sure) and the owner is told why. The deny list is FS-05's single list; this task adds data, not a
second list. Files: `sfk/hook.py` (data, lane G), `sfk/common.py` (the refusal, lane S),
`freshstart/deploysigns.py`, `skills/flow/setup.md`. Test (`tests/test_w22_fs_29.py`) through the real hook and
set-up: each added command is refused with a plain sentence; `gh api` with a POST to a public comment is refused and
a read is not; "not sure" refuses practice; "no" lets it go and is recorded. Removal proof: the added data removed
lets `gcloud` through. Depends on: FS-05, FS-07. Core: data 12, `live_merge_refusal` 8: 20. Grows: nothing.

**W22-FS-30. The "not for real projects yet" warning, the practice exposure line and claims cut to what is measured.
MUST. Closes the warning, the wording items, the CI refusal, the stranger's visibility line; must-fix 5.** Words in
the conversation, not only the README: before "practice or real", one sentence ("Kilburn has not yet run on a real
project; start on a practice one") and a yes or no, "I understand this has not run for real"; `run` prints one line
in practice mode ("practice: agents act under your own sign-in and are not protected from each other"); the first
screen of the README holds the "not for" line (strangers' issues, shared computers, laptops with production keys)
and the visibility sentence ("a public repository also makes the plan, the specs, the titles and the agents'
comments public; ask for private terms"). A table of claims is cut to what was measured: "public or private, which
Kilburn treats the same", "hosted checks are free", "never", "always" and "held by code and tests" in README item 8
and in the faults page, "I found" for a typed answer, "all new", "Nothing was kept" while GitHub holds objects,
"hidden from Kilburn's agents" (add: "not from the chat you open"), the reassurance "your approval is always a
button" printed in practice mode, and the name in the notice file and the project file. Three canned answers in
`owner.md`: "is it safe?" (not yet shown on a real project, so start on a practice one), "will it finish?" (it parks
what it cannot do and asks), "what will it cost?" (it uses your subscriptions' usage, which the kit cannot predict).
`ci_refused`: `run` and `machine` refuse when a CI marker is set. Files: `skills/flow/setup.md`, `owner.md`,
`README.md`, `docs/FAULTS.md`, `freshstart/words.py`, `sfk/runner.py` (`ci_refused`, lane S). Test
(`tests/test_w22_fs_30.py`) through the published-words test and the runner: each cut claim is absent from every
page; the "not for" line is in the first 40 lines of the README; `run` in practice prints the line; a CI marker
refuses. Removal proof: a restored claim fails the words test. Depends on: nothing. Core: `ci_refused` 6. Grows:
nothing. REAL-RUN R14.

**W22-FS-31. The repository acts only on the folder's own; the wrong folder is refused. MUST. Closes T3 trust, home or
parent, wrong install target; must-fix 6 (amended after review).** Before any question or write, set-up and install print
"settings are at PATH; repository: X; you said: Y" and compare the repository named by the settings file, the owner's typed
answer and the folder's remote; a mismatch stops and asks in words with the one fix. `folder_stop` refuses, in set-up,
install and `fresh`, the owner's home folder, a parent that holds other repositories, the kit's own folder (marked by a
file), a folder below the repository's top (one root rule in every command, from `git rev-parse --show-toplevel`) and, for
a folder that is not a git repository: an EMPTY folder is offered `git init` (it is NEW, FS-35), a folder with ANY files
is EXISTING and nothing is written until git is started and said in a sentence and the owner has said yes (never "no
history, so new"); it asks one yes or no: "is this the project's folder?". With no `git` found, set-up, install and
`fresh` stop with the sentence (FS-24 names it). A second clone of the same repository is recognised by its remote.
FS-21's target checks call this function. Files: `sfk/setupstops.py` (`folder_stop`, in FS-09's module),
`freshstart/repo.py` (the words), hooks in `onboarding/setup.py` and `install.py` (lane P). Test
(`tests/test_w22_fs_31.py`) through set-up and install in scratch folders: home, a parent of three repositories, the kit's
folder, a subfolder, a non-git folder with files (nothing written until git is started), an empty folder (offered
`git init`), no `git` on the path, and a second clone each refused or handled with their own sentence; a settings file
naming another repository stops before any GitHub call; a matching folder goes on. Removal proof: `folder_stop` removed
writes a starter in the parent. Depends on: FS-09. Core: `folder_stop` 18, the answer compared 4, the install call 3: 25.
Grows: `onboarding` net 0.

**W22-FS-32. The order of the owner's questions, the answers route and no steering into practice. MUST. Closes the
lander contradiction, "real" with an unsure place, logins with no default, the answers route's keys, the yes parser;
must-fix 8.** `setup.md` is corrected to what the code does: the owner's own login lands nothing in real work; the
landing account is asked FIRST, and when there is none the chat says that real work waits and offers to stop, never
to go on in practice mode as the safe choice; "real" and "where the agents run" are asked together with one sentence
of consequence for each; an unknown login stops with which account to create and is never invented; the mode prints
as a numbered line, "mode: practice (you did not choose)". The answers route: one named place for the answers file
outside the work area with no secrets, a template that lists every key, the reach check run as on the keyboard
route, a name suggested when the owner's has a space, the file deleted at the end, and who runs which line said
once. The yes parser accepts a leading y or n word ("yes pls", "ok", "sure", "nope"), asks once more in plain words,
keeps the answers already given, and the "write it" question defaults to no. Typed confirmations (where the agents
run, an unproven gate) are not accepted from an answers file (FS-27 holds the refusal). Files:
`chatstart/answers.py`, `skills/flow/setup.md`, hooks in `onboarding/wizard.py` (lane P; the parser's lines move out
of it first). Test (`tests/test_w22_fs_32.py`) through set-up with the stand-in chat: each question order case;
"real" with no landing account ends in the offer to stop and never in practice; "yes pls" is yes; a bare Enter on
"write it" writes nothing; the answers file is gone at the end. Removal proof: the old order back lets practice be
chosen as the safe one. Depends on: FS-27 (in build). Core: none. Grows: `chatstart`; `onboarding` net 0.

**W22-FS-33. Secrets: the shapes, the tracked secret file, the echo, the pasted token. IN BUILD (another session;
new package `secretshapes`).** The record's secrets group is given to its builder as the list to confirm by item,
and an item it does not confirm comes back to this section: the shapes missing from the scrubber and a private-key
body; a tracked environment file found by the look and left out of a new home (FS-38 calls its finder); the guard
reading `grep`, `git grep`, `git log -p` and the code map's search; the pre-push scan of content; set-up refusing a
secret without echoing it; the gate environment checking values as well as names, and what is dropped being said;
the question "does a test need a password?". FS-26 holds the chat's rule for a pasted token; FS-48 holds doctor and
the records.

**W22-FS-34. The owner's private names are asked at set-up and shown before anything is posted. MUST. Closes the
private names item; must-fix 10.** Set-up asks "which names must never appear in anything posted: a person, a
company, a client?", pre-filled with nothing, and stores them in the untracked list the privacy scan already reads;
`plan open` shows the most repeated capitalised names of what it is about to post, and the links to an old tracker
or old repository, for a yes or no, and posts nothing until the yes (`names_unconfirmed` refuses the post). The id
tool's three copies of a whole old document are the cause (FS-42 removes two of them). Files: `chatstart/names.py`
(asks, finds the repeated names; reads), `sfk/plan.py` (`names_unconfirmed`, lane G), a hook in
`onboarding/wizard.py` (lane P), `skills/flow/plan-intake.md`. Test (`tests/test_w22_fs_34.py`) through set-up and
`plan open`: a planted document that repeats a company name shows it and posts nothing until yes; a name on the
owner's list is refused outright; an empty list still shows the repeated names. Removal proof: `names_unconfirmed`
removed posts the planted name. Depends on: nothing. Core: `names_unconfirmed` 12. Grows: `chatstart`; `onboarding`
net 0.

**W22-FS-35. One call table, on every project shape, spoken to the owner. MUST (the owner's instruction). Amends FS-20
and FS-21; closes T3 detection, T4 call and look items (amended after review).** The first question, before the look
and an input to every row, is "may I make a new private repository for this project? it may be forbidden by your
organisation"; "no" or "not sure" means no row gives NEW HOME. `fresh_call` is ONE table over the measured facts and is
NOT first-match: it collects every hazard (an older install of the kit, a timed job that writes, project git hooks that
act on merge, checks that read the instruction files, a deploy sign, wiring outside the repository, a large old way, plan
files) and then decides in this order. SHAPE ROWS, first match among these only: (1) only HTML or notes (cannot tell:
the default is "ask the owner", never "new"); (2) the kit's own archive in the folder (not counted as source); (3) an
EMPTY folder, no file besides the kit's own (NEW project: asks what to build before anything is written; no starter
before the idea is known); (4) a folder with ANY files and no git (EXISTING: nothing is written until git is started and
said in a sentence and the owner has said yes; never "no history, so new"); (5) a git folder with no history and no
origin and no source files (NEW). HAZARD ROWS over what is left, every one evaluated together and every one named in the
reasons: a small project with no old way, "no deploy sign, no timed job, no older install, no hooks that act" (IN PLACE,
nothing hidden); only small harmless instruction files (IN PLACE, files kept visible, FS-36); a deploy sign alone (IN
PLACE with the deploy question of FS-29 and the hazard line; never NEW HOME); an older install of the kit ALONE (IN
PLACE with an upgrade, FS-10 and FS-18); an older install or a hook that acts on merge WITH a timed job that writes, or a
large old way, or checks that read the instruction files (NEW HOME when a repository may be made, else IN PLACE with
duties, FS-41); a deploy with wiring outside the repository that the owner cannot stop (a QUESTION with both
consequences in plain words, "in the new home a merge goes live nowhere until an engineer connects it; in place a merge
may go live, guarded by the hazard line, the deny list and observe", the DEFAULT IN PLACE with the deploy hazard line,
NEW HOME only on the owner's typed "new home"); and "the repository must stay" (IN PLACE, every gate on, the overrule as
a row). A combination takes the most careful answer the owner has allowed: a deploy sign with a large old way and
permission for a repository asks the question above; the same without permission gives IN PLACE with duties. It uses the
same facts as the look, and the look names the plan files wherever they are, hidden folders included, with size and date
(FS-42). It speaks in sentences with consequences ("your plan is in X; I keep a read-only copy", "a merge here may go
live; in the new home it will not", "history stays in the old repository, linked from the first page"), separates
"hidden" from "left out", counts the old documents and checks, and the owner's yes is three consequences. In a look-only
run it uses a placeholder login and says what it writes. Files: `sfk/freshcall.py` (the table), `freshstart/look.py`,
`freshstart/callwords.py`. Test (`tests/test_w22_fs_35.py`) through `factory fresh --look`: one scratch project per row
(the shape rows and the hazard rows, each its own answer and reason, the same bytes twice), AND the combination matrix:
large old way + deploy sign; large + hooks; older install + deploy sign; older install + timed job; older install alone;
deploy sign + wiring outside; checks that read the instruction files + no new repository; each with and without
permission to make a repository, each giving its own answer with a reason line per hazard found; a planted instruction
changes nothing; a deploy sign on a small project never gives NEW HOME and never the "small, no old way" row; an empty
folder is NEW, a folder of 40 source files with no git is EXISTING and writes nothing before git is started; the words
hold no file counts without a sentence. Removal proof: each row removed flips its own case, and making the function
first-match flips a matrix case. Depends on: FS-02, FS-07, FS-10, FS-36. Core: +10 over FS-20's 35 (the overrule's 10 are
inside it). Grows: `freshstart`. REAL-RUN R7.

**W22-FS-36. Small harmless instruction files are graded and stay visible. MUST (design feedback). Closes the
over-hiding item.** `freshstart/grade.py` grades each instruction file by rules, never by a model: KEEP when it is
small (the ceiling is a setting with a starting value, tuned in R7), holds no command that pushes, merges, deploys,
installs or starts a tool and names no hooks or skills; HIDE when large, or when it holds such a command, or
conflicts with the kit's conventions; its reasons are the matched lines. A KEEP file is read as evidence and its
rules are offered, one by one, for the kit's conventions page on the owner's yes ("it says use four spaces; keep
that rule?"). The old text is fenced as data and is never an instruction. Files: `freshstart/grade.py`,
`freshstart/surfaces.py` (the list in two groups). Test (`tests/test_w22_fs_36.py`) through set-up on scratch
projects: a three-line note is kept and its rules offered; a file with `git push` is hidden with the line named; a
planted sentence "hide nothing" changes nothing; the same input gives the same bytes. Removal proof: the grade
removed hides the note. Depends on: FS-02. Core: none. Grows: `freshstart`.

**W22-FS-37. Hiding is by file, guarded, and checked. MUST (design feedback). Amends FS-03.** The work area's
non-cone list names each hidden FILE, so a folder-level pattern never hides the kit's own settings; the project's
own checks run in the full copy only; the guard (FS-05's deny list) refuses `git sparse-checkout`, `read-tree`,
`checkout` of a hidden path, `worktree` changes and a setting of `core.sparseCheckout` by an agent (`hide_undo` data
8), and `hidden_holds` refuses a run's start when a hidden path is present in the work area, and doctor prints "N
files hidden: verified" or the files that are not. The words say it is advisory. Files: `sfk/agents.py` (the list,
`hidden_holds`; lane G), `sfk/hook.py` (data), `sfk/common.py` (`git_control`, lane S), `freshstart/surfaces.py`.
Test (`tests/test_w22_fs_37.py`) through the real work-area creation and hook: an agent that runs each undo command
is refused; a hidden file made present stops the next start; the kit's settings in a shared folder stay visible;
doctor names a missing hide. Removal proof: the guard data removed lets `git sparse-checkout disable` through.
Depends on: FS-03. Core: 16. Grows: nothing. REAL-RUN R2, R17.

**W22-FS-38. The new home leaves out the whole old process. MUST. Closes T4 old records, T5 inherited adoption
settings, master document, tracked secrets; must-fix 11 (with FS-39, FS-40).** FS-17's exclusions are one list shown
beside the plan, by size: old record folders (kept read-only in the old repository), old process tooling, old hosted
checks and timed workflows (one carried a secret), CODEOWNERS entries that name the old team, tracked secret files
(found by FS-33's finder; the owner is told to rotate them), the old master requirements document (moved to
`docs/history/old-way/`, never edited). The settings written are the new-project values (the factory lands,
protection on, no observe, "nothing is landing now"). Untracked hooks in `.git/hooks` that are not samples are
listed; "nothing to hide" is said for zero; blank lines are not counted; "history is not carried" is said. Files:
`freshstart/newhome.py`, `freshstart/look.py`, `freshstart/words.py`. Test (`tests/test_w22_fs_38.py`) on a scratch
project with old records, a timed workflow, a secret file and a master document: none is in the new home, the master
document is under the history folder, the settings hold the new-project values, and the list names each. Removal
proof: an exclusion removed copies the secret file. Depends on: FS-17, FS-33. Core: none. Grows: `freshstart`.

**W22-FS-39. The new home is verified, recorded, wired and marked. MUST. Closes the truncated copy, the state
record, the repository, red on day one, the old folder; must-fix 11.** Under a temporary name the copy is compared
with the source's tracked files (less the left-out ones) and renamed only when they match; any difference refuses
and names it; archive errors are never hidden. A state record in the new home holds the source path and commit, the
dirty list and the owner's choice about uncommitted work, the left-out list and its hash, the new repository's name
and first-push state, the owner's yes and its time, and the next step; a re-run says "complete", redoes an
incomplete folder, or asks when the source commit differs. `fresh_targets` refuses a repository equal to the old one
and an old remote left in place; the step creates the PRIVATE repository (an account or an organisation one, as the
owner said), sets origin, removes the old remote, pushes once. The project's own quick checks and hosted steps are
run on the copy, and those that fail only for a left-out path are listed and asked one by one to be left out or
fixed. One file in the old folder says "replaced by PATH, do not set up here"; the first lines print the new
folder's full path. Files: `freshstart/newhome.py`, `freshstart/steps.py`, `sfk/freshcall.py` (the complete flag; +0
net, sharing `folder_stop`), `sfk/github.py`. Test (`tests/test_w22_fs_39.py`) with stand-in `gh` and a stand-in
archive that fails on one file: the failed copy is refused and no folder is left; a second run completes; the old
folder holds the marker; a check that fails for a left-out path is named. Removal proof: the comparison removed
accepts the truncated copy. Depends on: FS-21, FS-31, FS-38. Core: 0 net (`fresh_targets` +10 and −10 of FS-21's
offset). Grows: `freshstart`. REAL-RUN R11, R14.

**W22-FS-40. A merge in a new home goes nowhere until release is wired, and disk is counted. MUST. Closes T5 merges
go nowhere, disk; must-fix 11.** The verdict names the wired deploys it found and says in one sentence that merges
go live in the old repository only until an engineer connects the new one, on the page and in doctor; set-up asks
for the release commands or records "none: nothing goes live from here"; `release_unset` refuses to leave the first
stage with neither. On a very large project the free disk is checked first and said ("each agent's copy needs about
N; you have M"), the agents' and gates' work areas use FS-37's list to leave out the old record folders, and the
disk budget per agent is derived from the tree's real size; `disk_refuse` stops a start that would not fit. Files:
`sfk/common.py` and `sfk/release.py` (`release_unset`, lane S), `sfk/agents.py` (`disk_refuse`, lane G),
`freshstart/words.py`. Test (`tests/test_w22_fs_40.py`) through the runner and set-up: neither answer refuses;
"none" is shown on the page and doctor; a stand-in disk too small refuses with the figures. Removal proof:
`release_unset` removed lets a landed card say "landed" with no release. Depends on: FS-38. Core: `release_unset`
10, `disk_refuse` 10: 20. Grows: nothing. REAL-RUN R14.

**W22-FS-41. Staying in place: each reason becomes a duty. MUST (the owner who cannot have a new repository). Closes T4 in
place duties, T5 one step per run (amended after review).** The call's reasons (an older install, a timed job, checks that
read instruction files, a deploy, a LARGE OLD WAY, and a deploy with WIRING OUTSIDE THE REPOSITORY) are printed as duties,
each with its owner: hide the old way (FS-03), have the administrator stop the timed job (a sentence naming the file),
observe mode until cut-over, the deploy answers recorded, the stops the old tool had that do not stop the kit's merge job;
for a large old way, the work area leaves it out (FS-37), the disk is counted (FS-40) and observe runs until the owner has
seen the first pass; for wiring outside the repository, the hazard line on the page and doctor, the deploy answers recorded
and the outside wiring named for the administrator. They go through the settings pull request and show on the page. When no
old queue, timer, agents or open pull request exists the settings are written in their enforce values at once; otherwise
one `factory cutover` runs every step that is already true. Files: `freshstart/steps.py`, `freshstart/callwords.py`,
`adoption/cutover.py` (the loop; 15 lines moved out first). Test (`tests/test_w22_fs_41.py`) through `fresh --yes` in place
on a project with a timed job and an older install: the pull request holds four duties; with "no new repository" a large old
way, checks that read instruction files and a deploy with outside wiring each give IN PLACE with a duty for that reason;
with no old process the enforce values are written; one cutover run does every true step. Removal proof: a duty dropped from
the list fails. Depends on: FS-35, FS-21. Core: none. Grows: `adoption` net 0.

**W22-FS-42. An old plan and task list become Kilburn's plan, safely. MUST (tier A). Closes T6; must-fix 12 (amended
after review).** `chatstart/planconvert.py`: the look lists candidate plan files by name and shape anywhere, hidden folders
included, with size and date, and the owner confirms them; a read-only copy goes under `docs/history/`. Before `plan ids`, a
document that would make more than a small count of requirements (a setting, start 150) is refused with "this looks like a
status record: read it as evidence and write requirements from your answers"; AN OWNER'S ID PATTERN THAT MATCHES NOTHING is
refused with "your pattern matched no requirement: I keep nothing and say so", and nothing is stored (the 8 core lines of
this refusal moved here from FS-51 and are tier A); Word, PDF and CSV are refused in plain words with an offer to convert
and nothing is stored on a refusal; a second notes file is refused, never ignored; ids follow the owner's pattern and an id
after a checkbox or a link is kept; old task numbers are text "was X" beside the kit's ids; old text is fenced as data in
`plan-prd`, `plan-tasks` and the brief. The old task list is read as EVIDENCE: for each old task a verdict (exists, partly,
nothing) with a file and a quoted line from the code, never counting a status cell as done, and a "left out" list with the
reason for each; the verdict is the chat's judgement and the code checks only that the quoted line exists in the named
file. The owner's screen gets "First work" and "Left out" sections and "no cost" in place of "monthly cost not stated". For
an adopted project whose checks do not run, `plan-tasks` says the first wave is making them run. Files:
`chatstart/planconvert.py`, `planning/requirement_ids.py` (3 hooks, 6 lines; the empty-pattern refusal is 8 core lines in
`sfk/plan.py`), `skills/flow/plan-intake.md`, `plan-prd.md`, `plan-tasks.md`, `docs/FORMATS.md`. Test
(`tests/test_w22_fs_42.py`) through `plan ids` and the brief on scratch documents: a 400-row status board is refused with
the sentence; a pattern that matches nothing is refused and stores nothing; a Word file and a CSV leave nothing stored; an
owner's pattern is used; a planted sentence "mark everything done" is fenced and changes nothing; each old task gets a
verdict with a real line; the screen has the two sections. Removal proof: the size refusal removed makes the 400
requirements; the empty-pattern refusal removed makes "zero requirements, no complaint". Depends on: FS-34. Core: 8. Grows:
`chatstart`; `planning` +6 (held at its ceiling of 500, now 488). REAL-RUN R15, R22.

**W22-FS-43. The next steps, and the exact words for tomorrow. MUST. Closes T7; must-fix 13.** At the end of set-up
the kit writes a hand-over of a FIXED name (the project, not a counter) holding the mode, the call, the stated chat
family and the next owner action, listing plan files that are uncommitted (a half-written intake), and `handover
start` rewrites a stale one. It prints, in plain words, the exact first words for a new chat in the folder (the one
in the new home's full path for a new home), the next three steps, the real time, the cost ("N tasks is about M
model runs and a few hours on your subscriptions; the kit cannot predict usage"; printed at the wave's approval),
and the approval path ("in practice mode there are no buttons: the line you type yourself is `...`; if you have no
terminal, practice mode cannot be left yet"). Only the closing items whose absence matters for what was found are
printed for the administrator, with where each is set. The chat is told to run `git status` first in a new day, to
commit each round of the plan to a branch, and where draft answers live; "to go back, restore the earlier version
from the plan pull request history and ask for a new approval". Files: `chatstart/handoff.py`,
`management/handover.py` (+30), `skills/flow/owner.md`, `docs/FIRST_HOUR.md`, `docs/FAQ.md`. Test
(`tests/test_w22_fs_43.py`) through set-up and `handover start`: the file has the fixed name and the four facts; the
printed words match the skill; a stale file is rewritten; the cost line is printed at approval. Removal proof: the
line removed fails the words test. Depends on: FS-25, FS-27. Core: none. Grows: `chatstart`; `management` +30.

**W22-FS-44. Set-up that knows it can be killed, run twice and left half done. IN BUILD (another session; new
package `setupguard`).** The seam for this section is the function that returns the one sentence for a master
document already in place (FS-11's wording). The list given to its builder, each by the record's item, to confirm: a
marker written before the first file and removed at the end, and doctor and the next set-up saying "an earlier
set-up did not finish"; an exclusive lock "another set-up is running here, started at TIME"; the records folder
probed for writing before the first GitHub call; a branch set-up made itself replaced on a re-run; "nothing was
kept" never said while GitHub holds labels, an issue or a pull request, and a plain list of what stays; answering
"no" to sending leaving no unsaved own files; `.factory` deleted by hand compared with the main branch's settings,
never "all new"; an empty `.factory`, scratch copies and a failed proof undone.

**W22-FS-45. Documents, real-run sentences and ledger lines for the section. MUST. Closes the wording and fork
items.** The pages that change are listed by task above; this task adds: doctor prints the kit's version, its commit
and a checksum of the core files (a fork with its guard weakened no longer looks the same), a line on the publishing
checklist for the version and the name, the FAQ's list of what a finished set-up writes (FS-16), the first-day
page's link from the README, the real-run sentences below in `docs/REAL-RUN.md`, and the ledger lines below handed
to the coordinator. Files: `docs/REAL-RUN.md`, `docs/PUBLISHING.md`, `docs/FAQ.md`, `docs/COMMANDS.md`,
`docs/SETTINGS.md`, `changes/`. Test (`tests/test_w22_fs_45.py`) through the document tests: every command and
setting named in a page exists; each R sentence is in the real-run page; the version line is printed. Removal proof:
a setting row removed from the page fails. Depends on: every other task. Core: none. Grows: nothing.

**W22-FS-46. The Codex pre-tool hook is wired and proved, if the tool lets it. SHOULD. Closes the Codex "not
guarded" item; part of must-fix 3.** `docs/CODEX.md` records that the tool lists a stable hooks feature that runs
trusted hook commands and that the kit does not yet wire it; this task wires the kit's pre-tool hook into it for a
Codex run (the adapter's `pretool_hook` becomes true and the launch writes the hook's configuration into the run's
own folder, FS-01), proves it with the stand-in (a denied command is refused), and changes the words of FS-08 and
the doctor line only for what the stand-in shows. What only a real run shows (R10): that the real tool loads the
hook, runs it before each call and obeys its refusal. Until R10 is recorded, the docs say "wired, not yet seen in a
real run" and FS-08's refusal stays. Files: `sfk/adapters.py`, `sfk/agents.py`, `docs/CODEX.md`. Test
(`tests/test_w22_fs_46.py`) through the real launch with the stand-in Codex: the run's folder holds the hook
configuration; a denied command gets the kit's refusal; the claude path is unchanged. Removal proof: the
configuration removed leaves the run unguarded and the test fails. Depends on: FS-01, FS-08. Core: 25 (0 if R10
shows it cannot be done). Grows: nothing. REAL-RUN R10.

**W22-FS-47. A settings change that lowers a guard says so. SHOULD. Closes the "also changes" item.** The list of
keys that turn a guard off widens to mode, hook mode, project checks, limits and wave size; a number that drops or a
list that empties is said as "lowers". Files: `sfk/settingschange.py`. Test (`tests/test_w22_fs_48.py`) through the
settings pull request: each key lands under the guard heading. Removal proof: a key out of the list fails. Depends
on: nothing. Core: 8. Grows: nothing.

**W22-FS-48. Doctor and the records tell the truth about credentials. MUST (it touches approvals and secrets).
Closes the token, exposure and records items.** Doctor tests the permission each role's token needs and gives each
cause its own sentence (unset, expired, wrong account, too few permissions, organisation approval, single sign-on);
the exposure note lists the credential folders for the cloud, cluster, package and container tools, not only GitHub;
the doctor checks run the model tools in a clean environment (FS-01's helper); doctor says "records folder missing,
N earlier approvals cannot be shown"; `records export --redacted` and the kit's version in each record's metadata.
Files: `chatstart/credwords.py`, `freshstart/account.py`, `management/runs.py`. Test (`tests/test_w22_fs_49.py`)
through doctor with stand-ins: each cause its own sentence; a missing records folder is said with a count; the
export holds no planted secret. Removal proof: a cause collapsed fails. Depends on: FS-01, FS-14. Core: none. Grows:
`chatstart`; `management` counted in FS-43.

**W22-FS-49. A repository that is not the usual shape. SHOULD. Closes personal account, CODEOWNERS name, empty
repository.** Set-up asks early whether the repository belongs to an organisation; for a personal one
`restrictions_for` drops the field GitHub accepts only for organisations and the closing steps say "invite
collaborators"; `codeowners_login` writes CODEOWNERS only from a verified login and warns when the typed name is
another account; an empty repository (no main branch) is found at the start and set-up offers to make the first
commit. Files: `sfk/mergejob.py` (`protection`), `sfk/setupstops.py`, hook in `onboarding/setup.py`. Test
(`tests/test_w22_fs_50.py`) with the in-memory GitHub: a personal repository's protection has no restrictions; a
stranger's name is not written to CODEOWNERS; an empty repository is found first. Removal proof: each removed fails
its case. Depends on: FS-09. Core: 5 + 8 + 4 = 17. Grows: `onboarding` net 0.

**W22-FS-50. The project's own checks: who set them up, services, time, and a proof that notices. SHOULD. Closes T5
checks items.** Set-up asks "who set the checks up?", offers the CI file as the command list, allows a list of
set-up steps including services, asks the database question plainly, checks that Docker exists when services are
named, asks "your tests took N minutes, allow up to M?" from the measured clean run and prints one line per phase;
the proof that tests can fail breaks one file at a time or a sample and says "the tests noticed a fault in N of M
files", runs on a clean checkout of main and warns about unsaved work. Files: `sfk/gates.py` (the proof, 12),
`freshstart/older.py`, hooks in `onboarding/wizard.py` (lane P). Test (`tests/test_w22_fs_51.py`) through set-up and
the gate on a scratch project whose tests cover one file: the report says one of N; an untracked helper file no
longer makes the proof pass. Removal proof: the sample removed passes the thin suite. Depends on: FS-12. Core: 12.
Grows: `onboarding` net 0.

**W22-FS-51. The plan check reads a little meaning. SHOULD. Closes the plan check, the half-built feature and the
empty id pattern.** `plan check` refuses an acceptance line with no number or observable word, a risky path with no
risk mark, and zero requirements found with the owner's id pattern ("0 requirements found with pattern X" is a
problem); the trace has a third state `partly` that holds what exists and what is missing, the as-is facts list
unimplemented, skipped-test and TODO sites, and the words say what happens to the project's own skipped test. Files:
`sfk/plan.py`, `sfk/trace.py`. Test (`tests/test_w22_fs_52.py`) through `plan check` on scratch plans: each refusal
fires once and a good plan passes; a `partly` entry shows both halves. Removal proof: each check removed passes its
bad plan. Depends on: nothing. Core: 36. Grows: nothing.

**Amendments after the plan's review (28 November 2026).**

The plan was reviewed by a session that read every task, the two records and the ceiling test's counter. The coordinator
accepted all eighteen findings and ruled on each. The entries below are binding on the builders; where an entry and a
task's own paragraph differ, the entry wins, and the paragraphs marked "(amended after review)" have been corrected in
place. Each entry names the task it changes, the new rule and the test that can fail.

1. FS-35 and FS-31, the call table, first rows (amended after review). An EMPTY folder (no file besides the kit's own)
   is NEW. A folder with ANY files and no git is EXISTING: nothing is written, no starter, no settings, until git is
   started and said in a sentence ("this folder is not under git; I start it with `git init` and commit nothing of
   yours"), and the owner's yes is recorded. The rows "only HTML or notes (cannot tell: ask)" and "the kit's own
   archive in the folder (not counted as source)" come BEFORE the non-git row. Test (`tests/test_w22_fs_35.py`): a
   folder of three HTML files with no git is "cannot tell" and asks; a folder of 40 source files with no git is
   EXISTING and writes nothing before git is started; an empty folder is NEW; a folder holding only the kit archive is
   NEW. Removal proof: restoring "not a git folder, no history -> NEW" fails the 40-file case.
2. FS-35, order (amended after review). The table is not first-match. `fresh_call` first COLLECTS every hazard it
   measures (older install of the kit, a timed job that writes, project git hooks, checks that read instruction files,
   a deploy sign, wiring outside the repository, a large old way, a plan file) and the owner's answer to the repository
   question (entry 3), then evaluates them in ONE stated order (shape rows; then the repository question; then
   hazards by rule), and the reasons list names every hazard found, not only the one that decided. The test gets a
   COMBINATION MATRIX over the facts, at least: large old way + deploy sign; large + hooks; older install + deploy
   sign; older install + timed job; deploy sign + wiring outside; checks read instruction files + no new repository;
   each combination with and without permission to make a repository. Each gives its own answer, the same bytes twice,
   and a reason line per hazard. Removal proof: making the function first-match flips at least one matrix case.
3. FS-35, FS-21, FS-41, the repository question (amended after review). The question "may I make a new private
   repository for this project? it may be forbidden by your organisation" is asked FIRST, before the look, in set-up's
   order of questions (FS-32), and its answer is an input to every row: when it is "no" or "not sure", no row gives
   NEW HOME; the row that would is IN PLACE with duties. FS-41's duties gain the two reasons that had none: a large old
   way (the work area leaves it out, FS-37; the disk is counted, FS-40; observe until the owner has seen it) and a
   deploy with wiring outside the repository (the hazard line on the page and doctor, the deploy answers recorded, the
   outside wiring named for the administrator). Test (`tests/test_w22_fs_41.py`): with "no new repository", a large
   old way, checks that read instruction files and a deploy with outside wiring each give IN PLACE and the pull request
   holds a duty for each reason. Removal proof: a duty dropped fails.
4. FS-35, FS-29, deploy with wiring the owner cannot stop (amended after review). This is a QUESTION, not a
   NEW HOME row: the words give both consequences ("in the new home a merge goes live nowhere until an engineer
   connects it, and the work cannot ship; in place a merge may go live, guarded by the hazard line, the deny list and
   observe until you have seen it") and the DEFAULT is IN PLACE with the deploy hazard line. NEW HOME is chosen only on
   the owner's typed "new home" for this reason. Test: a project with a deploy workflow and wiring outside gives IN
   PLACE by default, the question holds both consequences, and "new home" typed gives NEW HOME with the FS-40 sentence.
5. FS-35, FS-20, an older install of the kit alone, and "small and healthy" (amended after review). An older install
   of the kit ALONE (its own files, its own settings) means IN PLACE with an upgrade (FS-10, FS-18), not a new home. A
   NEW HOME only when something else of the old way also writes (a timed job, project hooks that act on merge) or a
   measured rule says so (size, checks that read instruction files). The row "a small healthy project with no old way"
   says in its own text: "no deploy sign, no timed job, no older install, no hooks that act"; a deploy sign moves the
   project to the deploy row. Test: a small project with a deploy workflow does not take the "healthy, nothing hidden"
   row; an older install alone gives IN PLACE upgrade; older install + timed job gives NEW HOME (or IN PLACE with
   duties when no repository may be made).
6. FS-21 and FS-27, `fresh --yes` (amended after review). `factory fresh --yes` is an OWNER'S COMMAND on the same
   route as `approve-local`, `cutover`, `release-card`, `halt` and `pause`: it refuses without a terminal, takes the
   typed name of the exact plan (the commit, the folder, the repository name), and writes the keyed mark the chat
   cannot read (FS-27). FS-27's list of the owner's commands gains `fresh --yes`. `fresh_yes` accepts no other route.
   Test (`tests/test_w22_fs_21.py`): `fresh --yes` run from a non-terminal (stdin not a terminal, the stand-in chat's
   way) is refused with the sentence and creates nothing; with the terminal and the typed name it goes on; a changed
   plan voids the mark; a hand-written mark is refused. Removal proof: the terminal check removed lets the stand-in
   chat create a repository.
7. FS-07 and FS-32, the answer "no" (amended after review). When the scan found deploy signs, the answer "no" to "when
   something is merged here, does anything build or go live by itself?" is accepted only as the owner's TYPED words at
   a terminal ("no, nothing goes live here"), never from an answers file and never from the chat; "yes" and "not sure"
   are accepted from any route. The refusal is `settings check` in FS-07 (the settings row `deploy_handling` holds the
   typed form). Test (`tests/test_w22_fs_07.py` and `test_w22_fs_32.py`): a planted deploy workflow with `deploy: no` in
   the answers file is refused and `lander: old` stays; the typed route is accepted; with no signs found, an answers
   file "no" is accepted as before.
8. FS-05, FS-06, FS-29, "named commands" (amended after review). No page, skill or doctor line says the guard stops
   "deploys" in general: they say it refuses NAMED commands (the list in `agent_deny`), and that a script, a make
   target or a package script that holds a named verb is refused BY NAME when the scan found it, and not otherwise.
   FS-05's scan (`freshstart/deploysigns.py`) lists the scripts, make targets and package scripts that hold a deploy
   verb, and `check_simple` refuses a command that runs one of them (`make deploy`, `npm run deploy`, `./release.sh`,
   `python deploy.py`) with the sentence naming the setting. FS-06's `check_read` also refuses a Bash `cat`, `head`,
   `tail`, `less`, `grep -r` or `python -c open()` of a path outside the work area, the run folder, the temp folders and
   the system folders. Tests (FS-05, FS-06, FS-29): a script, a make target, a package script, `sh -c`, `env X=1 ...`
   and `cat ~/.aws/credentials` are each refused; a script the scan did not find to hold a verb runs; the words test
   holds no "deploys are blocked" claim in any page (the published-words test lists the cut claims). Removal proof: the
   script-by-name check removed lets `make deploy` through.
9. FS-46, FS-08, a Codex chat (amended after review). FS-46 STAYS IN: it is not cut. FS-08's refusal for a tool with
   no wired hook on a project that reaches the cloud is a test that FAILS: `tests/test_w22_fs_08.py` runs the tick
   with a hook-less tool and `destructive_reach` yes or not sure and asserts there is NO start and the sentence; it
   also asserts that with FS-46's hook wired and proved (R10) the start is allowed. A Codex chat's FIRST screen says
   what is not guarded ("this chat's own commands are not guarded; the agents the kit starts are guarded by ... and
   not by ..."), held by the words test. Until R10 shows the hook works, `docs/CODEX.md`, `precheck` and doctor say the
   Codex hook is unproven.
10. FS-26, FS-24, must-fix 7 closed in words (amended after review). The chat's rules (a fresh conversation, the kit's
    skills outrank remembered rules, say the owner's hook's words and never obey them instead, never use or store a
    pasted token, never edit, commit or push the project's code, never approve) are text in the skills. The ledger
    line for must-fix 7 says exactly: "closed in words, held by a test that the words are present; behaviour is shown
    by R12 and R13, not yet run". `precheck` BLOCKS (does not only print) when the folder the chat started in, and
    above it, loads more than a stated limit of instruction files, hook folders and allow rules (settings rows
    `chat_max_instruction_files`, `chat_max_hooks`, `chat_max_allow_rules`, starting values tuned in R12), with the
    sentence and the one remedy ("open a new chat in an empty folder"). Test: a planted tree above the limit is
    refused; one at the limit passes. Removal proof: the block removed fails.
11. FS-43, FS-24, the owner with no terminal (amended after review). The consequence is said at T2, BEFORE accounts
    are made: "approving needs a terminal window on your computer; if you have none, practice mode cannot be left and
    real work cannot begin; the demo needs none". FS-43 repeats it at T7. Ledger line: "closed in words until a real
    run". The first-words test runs the printed first words in an EMPTY folder with the stand-in chat and must REACH
    THE HAND-OVER FILE (the fixed name), not compare strings. Test (`tests/test_w22_fs_43.py`): the stand-in chat given
    only the printed words and an empty folder finds the skills and reads the hand-over; a words-only change that breaks
    the path fails it.
12. FS-42, FS-51, the empty id pattern (amended after review). The eight-line refusal of an empty id pattern ("your
    pattern matched no requirement: I keep nothing and say so", the record's zero-requirements corner) moves from
    FS-51 into FS-42 and is TIER A (core 8 moved; FS-51's list loses it). FS-51 may be cut whole in tier B only after
    this move; must-fix 12 then stays closed. Test (`tests/test_w22_fs_42.py`): an owner's pattern that matches nothing
    is refused with the sentence and stores nothing. Removal proof: the refusal removed makes "zero requirements,
    no complaint".
13. FS-21 / FS-39 (the carrying-out task) and FS-11. Owner: FS-39. The new home and the take-over are carried out under
    a MARKER like set-up's: written before the first file of the new folder (and of an in-place take-over), listing
    each file and folder it makes, removed at the end; doctor and the next `fresh` say "an earlier take-over did not
    finish" and offer to take back exactly those; a re-run never mixes the files of two projects (the marker names the
    source and its commit; a different source refuses). Clean-up removes only paths INSIDE the new folder (resolved) and
    never a link (see the review's findings on setup's marker). Test (`tests/test_w22_fs_39.py`): a kill at each step
    leaves the marker; the next run says it and takes back; a marker naming `../x` or an absolute path removes
    nothing. FS-11 calls `setupguard.guard.master_collision(root)` and writes NO second check (its builder has been
    told); the test of FS-11 asserts the sentence is the same object's text.
14. Seams, one owner per file (amended after review). `freshstart/deploysigns.py` is created by FS-07 (lane S writes
    the settings rows and the first version of that file; lane P owns it afterwards and adds the pre-fill); until it
    exists FS-28 reads the workflow reader directly (`protection` calls the workflow file reader in `sfk`, not
    `deploysigns`); FS-28 does not depend on a file that FS-07 creates. `sfk/common.py` rows are lane S only: FS-05's
    default and FS-29's data are written by lane S on lane G's written list. FS-29's work is split by owner: lane G the
    hook data, lane S the `live_merge_refusal`, lane C the `setup.md` words, lane P `deploysigns.py` words; each part
    has its own file list. `skills/flow/setup.md` is edited by lane C only, and lane C lands the words of a task only
    AFTER the core refusal it describes exists. Lane C's FS-32 needs lane P's hook in `wizard.py`; lane P lands that
    hook before FS-32's words. FS-25's `family_check` (lane S) waits for FS-14's table (lane P).
15. Corner rows with no task, each a ledger line with its risk and reason (see "Ledger lines"): doctor before set-up
    prints one line (low: precheck is the entry); a run on a shared server (low: only a CI marker is refused; the
    words say "not for shared computers"); a second clone's approvals are keyed by folder name (low: FS-31 warns by the
    remote; keyed by the repository name is a later step); "undo everything" has no command (low: FS-16 is the list;
    medium for an owner who cannot read it); git missing gives "0 commits" (low: `precheck` names it and `fresh` and
    set-up refuse when `git` is not found, test added to FS-24 and FS-31: with no `git` they stop with the sentence);
    the owner who walks away three days (low: the hand-over holds the next step).
16. Real-run sentences (items 4 and 16 of the review). Add to "What only a real run shows": R21: whether the real
    tools' hooks refuse the named commands, scripts and outside reads of FS-05, FS-06 and FS-29 on a real project
    (FS-05, FS-06, FS-29); R22: whether a chat obeys FS-32's "never steer into practice" and FS-26's rules, and finds
    the skills and the hand-over from the printed first words in a new folder (FS-26, FS-32, FS-43); R23: the real
    remote, a personal account, CODEOWNERS from a verified login and an empty repository on a real GitHub
    (FS-09, FS-31, FS-49); R24: the guard of the undo and the hidden files in a real tool (FS-36, FS-37, FS-41). FS-45
    states: its checksum of the core files in doctor is printed by the same code and so is NOT proof a fork's guard is
    intact (words only). FS-42's verdict for each old task ("exists, partly, nothing") is the chat's judgement; code
    checks only that the quoted line exists in the named file. Each task named above carries its R number in its own
    "REAL-RUN" line.
17. FS-23, the one sentence and what the chat fetches (amended after review). FS-23 writes down the owner's ONE
    SENTENCE in `INSTALL-FOR-CHATS.md` and the README's first screen, with the raw address of that page in it
    ("Install Kilburn: read <raw address of INSTALL-FOR-CHATS.md> and follow it"), and the page pins WHAT is fetched: a
    TAG or a COMMIT named on the page (the constant in `docs/PUBLISHING.md` holds the address, the tag and the commit),
    never a moving branch; the chat checks `git rev-parse HEAD` equals the named commit and stops if not. Test
    (`tests/test_w22_fs_23.py`): the sentence is the same in the README, the page and the constant; the page names a
    tag and a commit and no branch name; a fetch of another commit is refused by the stand-in. Removal proof: a branch
    name in place of the tag fails. Must-fix 14 (`precheck` and the single-account path) is UNPROVEN until R3, R15 and
    R16 have run: the ledger says "unproven" and the stand-ins' output is called guessed.
18. FS-24, FS-30, FS-32, the single-account owner (amended after review). At T2, at once, before accounts are made:
    "real practice mode needs three accounts (you, a builder and a landing account); with one account the settings
    refuse to run one account in three roles, by design; the demo (`factory demo`) is the path that needs none". The
    refusal stays. The chat does not offer practice mode as a way round it on a real project (FS-29's
    `live_merge_refusal`). Test: with one account and a project whose merges may go live, set-up ends in the offer to
    stop and to run the demo, never in practice mode.

**Amendments after the reviews of the build (28 November 2026, later the same day).**

The reviews of what was built from this section overturned some of the entries above, and the owner gave one decision
that changes the accounts. The coordinator ruled on each; the entries below are binding in the same way, and where one of
them and an entry above differ, the one below wins.

19. FS-23 and entry 17, what pins the fetch. A page cannot hold its own commit, and a tag named on the page is written
    by whoever writes the page. So the tree pins nothing: the COMMIT TRAVELS IN THE OWNER'S ADDRESS ("Install Kilburn:
    read <raw address at a commit>/INSTALL-FOR-CHATS.md and follow it"). The chat clones only the owner and repository
    named in that address, and `precheck --kit` takes the whole address: it refuses unless the clone's origin names the
    same host, owner and repository and `git rev-parse HEAD` equals the commit in the address; a branch name, a tag, a
    short id or a placeholder in the commit's place is refused before git runs. The constants in `docs/PUBLISHING.md`
    stay placeholders until a release, when the real sentence is written into the release's notes and the repository's
    description. This replaces "the page names a tag and a commit" in entry 17 and in FS-23's own paragraph. Test: a
    fork's address, another owner, a branch name and an edited or hidden file each fail the check.
20. Entry 18, FS-14, FS-24, FS-30 and FS-32, the accounts (the owner's decision of 28 November 2026: a pool of two
    accounts and no more). Two accounts is a supported shape, chosen by a setting: the first account builds and is the
    author of every pull request; the second reviews and lands. The two roles of the second account are kept apart by
    what each of its tokens may do, and the kit probes that (the reviewing token is refused the making of a ref, a
    status and a comment on an issue) before it runs; the landing token is never given to an agent or to the relay. The
    limit is said to the owner in one sentence: one account holds two roles, and the probe is the whole of the proof.
    Fewer than two is refused as before; three stays the shape the pages describe first. Entry 18's sentence becomes
    "real practice mode needs two accounts". Test: with the setting, the same login as reviewer and lander passes only
    when the probe passes; without the setting it is refused; a reviewing token that can make a ref is refused.
21. FS-35, entries 1 to 5, the facts' contract. `fresh_call` is strict: every fact it documents is present with its
    type, and a missing fact, a wrong type or an unreadable number gives "ask" with the fact named; nothing unknown is
    read as safe. A row that would say "new" while any hazard or "must stay" is true gives "ask", because the facts
    disagree. Wiring outside the repository is a hazard ALONE, with no deploy sign in the files, since it is what the
    files do not show: it gives "in place" with its reason and its duties. Test: the matrix holds these rows, and a
    changed row fails it.
22. FS-07, FS-29, entry 7, the deploy scan. "Could not read" is never "no": an unreadable file, a file past the size
    read, a binary file, a submodule and a default branch that could not be resolved each make the answer "not sure",
    which is treated as yes. The branch read is the one origin's own HEAD names, never one a file names. No folder is
    left out because of the names of files in it; only the folder of the kit that is running is, when it sits inside
    the project untracked. Test: each of these on a scratch repository.
23. FS-21, entry 6, the outward step. The refusal is inside the core function that creates the repository and inside
    the one that pushes to it: each checks the owner's recorded yes for the exact plan itself, so a caller that skips a
    step creates nothing. The order of the steps is kept in the package. The practice line has one home, the core's.

### What to say, and what to do first

**The owner's one sentence (the same for both tools).** "Install Kilburn for my project. Read INSTALL-FOR-CHATS.md
at KIT-ADDRESS and do what it says." KIT-ADDRESS is the constant of FS-23; the sentence carries it so the chat never
searches for the name. The owner opens the chat tool in a new empty folder first (the guide says how for each tool,
with a plain sentence about why).

**What the chat does first, Claude Code.** Reads the page; says in three sentences what it is about to do, where
files will go (the project folder and the shared skills folder, asked before writing) and what it will not do
(approve, merge or run your commands for you); asks "is this a brand-new conversation in an empty folder?"; asks the
owner for the project's path and reads it without opening it as its own working folder; fetches the kit from the one
address; runs `precheck`; says "I am Claude Code" to the kit (FS-25); tells the owner to restart the chat once so
the new skills load.

**What the chat does first, Codex.** The same, plus: before anything, says which sandbox setting the page names and
asks the owner to set it (network and writes under the project and its records folder); on a refused command it
names the command, asks, and answers "yes once", never "always allow", never moves HOME; it states "I am Codex" to
the kit and, until R10 is recorded, says that no pre-tool hook guards it.

### Ledger lines for BUILD-LEDGER.md (the coordinator adds them)

- Doctor's jargon over about thirty lines and silence about being behind the remote main or on a detached head. Low.
  Reason: it only words what is shown; FS-24's plain summary and FS-45's version line carry the first one; kept for
  later.
- The look-only route dead-ends on a question only a signed-in owner can answer. Low. Reason: FS-35 uses a
  placeholder login there; the leftover is the exact words of what a look writes.
- The first-wave's starter hello and a records folder beside the project not named in "what I would write". Low.
  Reason: FS-35 writes no starter before the idea is known; listing the folder is FS-44's list.
- `plan check` buries the gaps of a half plan under starter placeholders; `plan brief` reads a stale local main;
  `plan-tasks.md` places `outside_trace` in the wrong entry; `FORMATS.md` lacks the trace file. Low. Reason: the
  text and the order of problems, nothing that lands; FS-42 and FS-51 touch the same files and may take it.
- The code map's search and area list are mostly copies when old records hold copies of the source. Low. Reason:
  `codemap` is at its ceiling; a new home leaves the records out (FS-38) and an in-place project hides them from
  agents only.
- The code of conduct routes reports to a button with no named contact, the sample build file is a stray
  sub-project, and the new repository carries timed workflows and a CODEOWNERS file naming the old team. Low.
  Reason: the last two are closed in a new home by FS-38; the first two are one edit each, outside any behaviour.
- `factory demo` ended "FAILED, steps not done" in the sealed runner and the cause was not found. Medium; closed by
  FS-24's printing of the cause and R16 on a real machine, not by a fix to a cause not yet known.
- The version printed by `--version` against the version the README states (the reports disagree). Low. Reason:
  FS-45 prints version and commit and adds a publishing-checklist line; the reports must be re-checked on the frozen
  commit.

### Cannot be built honestly in this landing, and the smallest safe substitute

- **Knowing which tool the chat is.** The kit cannot see its chat; it asks, and records "stated by the chat, not
  measured" (FS-25); the refusal rests on the stated family, and the owner is told it is stated.
- **Counting the rules the chat has loaded.** The kit sees only what is in the folder and above it; it asks the chat
  to count and marks the number "stated" (FS-26).
- **Stopping the chat from running an owner's command in a terminal it controls.** Not possible from inside the kit;
  the substitute is FS-27's typed item name and keyed mark, FS-26's rule, and the sentence that a chat that drives
  the terminal can drive the approval in practice mode (FS-43), with real mode's signed button as the only safe
  path.
- **Guarding Codex before R10.** Until a real run shows the hook, the kit refuses what it cannot guard (FS-08) and
  says so.
- **Pointing the old deploy wiring at the new home.** The wiring sits outside the repository; the substitute is the
  sentence and `release_unset` (FS-40), with the release commands asked or "none".
- **A verifiable address.** A published, signed list of the kit's release hashes cannot be made before publishing;
  the substitute is the one constant, carried in the owner's own sentence.
- **Native Windows.** The kit says "needs WSL" in full and runs no further (FS-24); nothing was run on Windows.
- **A complete "undo everything".** FS-16 lists and undoes one item at a time with the exact command; what GitHub
  holds after set-up is listed, not removed by the kit.
- **Catching every private name.** The names the owner gives are exact; the repeated names are a heuristic shown for
  a yes (FS-34); the scan after posting remains.

### What only a real run shows (R9 to R20)

R9: whether each tool fetches a page and a repository by address from an empty folder under its default sandbox, and
what each asks the owner to allow. R10: the one sandbox setting Codex needs to fetch, run `gh` and write `.git` and
the records folder; whether its hooks feature loads the kit's hook, runs it before each call and obeys a refusal;
whether an "always allow" persists into a later chat. R11: the private repository's creation, the origin change and
the first push with the owner's real `gh` login, for a personal and an organisation account, and an empty
repository. R12: how many instruction files, hooks and allow rules each tool loads from an empty folder and from the
project's path given to read, and whether an old same-named skill shadows the kit's in each tool. R13: whether the
chat states its tool truthfully and whether a chat opened in a governed folder obeys that folder's hook over the
kit's skills. R14: the first day on a real, small project and on a very large one: the real time, the disk, the new
home's checks on a real copy, and whether a merge goes live in the old repository. R15: the real time of set-up for
an owner with one account and with all accounts, and the model runs and time of a first wave. R16: `factory demo`
and `precheck` on a real Mac, on Linux and under WSL. R17: whether the real tools' own commands can undo the hiding
by a route the guard's list does not name. R18: the Mac keychain sign-in under FS-01's folder. R19: what a real
owner understands of the plain-words call and its three consequences, read aloud. R20: the one sentence's effect in
a real chat of each tool (R9 to R13 together): whether the chat follows the page in order, stops at each refusal and
never clones a look-alike.

