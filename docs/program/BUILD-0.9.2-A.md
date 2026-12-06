# 0.9.2, track A: what is approved is what was asked (design only)

This is a plan, as of 2 December 2026 and revised twice on 2 December 2026 (after the other model family's review, and
after the second outside audit's rulings), for track A of release 0.9.2 (a design): faults an outside audit found,
each reproduced against the real code (KI-70, KI-71, KI-72). Status: designed, nothing built, and nothing is built
before the owner has answered the question of the core's number and the design review is back. No product code goes in
with this page; the failing tests are in `tests/test_known_issues_092.py`, each marked `expectedFailure` with its id
(the gate stays green, and a test turns into an "unexpected success" the day its fault is fixed: whoever fixes it
removes the mark). It is kept as written; what is true now is in the [PRD](PRD.md) and the
[build ledger](BUILD-LEDGER.md).

Each task has the same parts: what is wrong today (with the line it is at), the design (the functions that change, the
shape of the data, the migration), the search for the same fault elsewhere (the query and what it found), the acceptance
tests (a case that must fail today and a control that must keep passing) and, in the section "Where the code goes", how
many lines. The track's tasks are T1 to T5, T11, T15, T16 and T17; T3 and T4 are one change.

## What the reviews decided

The first review's six blocking points and nine small ones, and the second audit's seventeen rulings, are adopted as
decisions. Where they differ, the later one stands.

- The merge job asks the same check as the runner (T2). A trusted reply, and the owner's answers to the card's
  questions, count as a change of the brief; prose is normalized, code is not (T2).
- Every role renders Goal and Acceptance from the resolved sections; a heading inside a code fence starts no section
  (T1).
- The void dismisses approvals only (T17, which lands before T2).
- T3 and T4 are built as one change: an old signature skips only the fixed set of `task:` keys the version-2 signature
  added, never an `R-<n>` or `name:` key; a requirement absent from the signature is worded as no longer assigned; paths
  are not sorted; the reviewers are shown the must-not and undo sections; a task moved to another wave is held (T16).
- Risk labels are add-only: a risk label stays until an owner takes it off by hand (T5, replacing the label-events
  removal).
- A card that keeps failing review is judged four times at most, and the park says how many builds were made (T11); a
  runner that dies loses no review round (T15).
- The upgrade voids nothing: the queue's first rewrite of an open card and the runner's first seeding of its brief line
  run in no fixed order, and an add-only rewrite re-seeds the line in the same step (T4, T2).
- The ledger's round lines carry the head, one parser in the package serves this track and track C, and
  `dismiss_reviews` keeps its `states=` argument (T15, T17).
- The code goes in a new package outside the core, with a line estimate per task.

## The faults in a paragraph each

**KI-70.** A person with write access can answer a card with a `## Goal` or `## Acceptance` section in a reply; the
builder's prompt shows it (`flow.replied_sections`, used in `prompting/build.py:148`). The roles that review the work
are shown the card body alone (`evidence.gather`, `evidence.py:91`). A card whose only Acceptance is in a reply is
built against it and judged against nothing, by all seven review roles; when a later reply replaces an earlier one the
builder is shown both and the reviewers neither. A reply that changes the brief after the checks approved the build
leaves the approval standing, in the runner and in the merge job alike. And the way an approval is withdrawn,
`dismiss_reviews`, takes everything: a person's and a checker's request for changes go with the approvals.

**KI-71.** What a card was built under is a signature kept in its state (`req_sig`). It misses things in four ways: a
requirement newly assigned to the card is never compared; the signature hashes only a task's goal, acceptance and
paths, so a change to what it must not change, how it is undone, what it depends on or its risk reaches nobody; the card
the queue writes leaves out the must-not and undo lines and is never rewritten; and the risk labels are set once, when
the card opens. A task moved to another wave opens a second card, and a card that waits for a person swallows a change
made meanwhile.

**KI-72.** A re-cut the machine asked for, once it has landed, gives the build side a fresh set of attempts and a fresh
set of review rounds, and takes the other family's one extra run back: a card is judged seven times where the documents
say four at most (`tests/test_known_issues_092.py` counts seven, end to end). A review round reaches the card's record
only after the builder run that the rejection starts, so a runner that dies after the builder pushed loses the round:
thirty verdicts and no park when every rebuild dies.

## Where the code goes, and how many lines

The core is `scripts/factory.py` and `scripts/sfk/*.py`. Everything in track A is decided in `scripts/sfk`, so the
build keeps the core to call sites and puts the work in a new package, `scripts/brief/` ("what the card asked for": the
brief, its signature, the check, the labels, the body, the counters; it reads and computes, and the core decides what to
do with the answer). The package follows the earlier moves out of the core: a reviewed path in
`tests/test_what_the_core_calls.py` (each name the core takes from it is listed as drawn, read or owed), and a test that
ties each function to its caller. The maintainers decide the package's ceiling in the change that opens it; the build
proposes the number below. The owner is asked to raise the core's limit by 200 lines for all three tracks; nothing is
built before the answer.

Estimates in lines (plus or minus a third; the build recounts and reports before it uploads):

| Task | Core call sites (`scripts/sfk`) | Package (`scripts/brief`) |
|------|--------------------------------|---------------------------|
| T1 the brief | 6: `flow.facts`, `evidence.gather`, the fence-aware `flow.sections` (2) | 55: `resolve.py` (the brief, the fences), `prompting/build.py` (in its own package) |
| T2 the check | 6: `flow.decide`, the runner's line, the merge job's refusal | 70: `guard.py`, `normal.py` (the normal form), the record clause for `flow.removed_record` |
| T3 and T4, one change | 14: `requirements_changed`, `plan.requirement_signature`, the runner's seeding, the queue's call | 90: `signature.py`, `body.py` |
| T5 the labels | 4: the queue's call | 35: `labels.py` (add, and the note) |
| T11 the rounds | 5: the decision, the runner's reset | 20: `rounds.py`, the park words |
| T15 the record before the run | 5: the runner | 10 |
| T16 a task moved | 2: `queue.run` | 15 |
| T17 approvals only | 2: the two `dismiss_reviews` calls | 8 (`github.dismiss_reviews` and the fake) |
| Total | about 44 | about 300 |

The verifiers' estimate of the core for the whole track was about 40; this table says 44 and the build keeps to the
lower of the two where a call site can be shared.

## T17: the void dismisses approvals only (lands before T2)

**Today.** `runner.py:703-706` dismisses the reviews of a pull request with `gh.dismiss_reviews(pr, note)` when a
decision carries `void`: every review of the head that GitHub allows, a person's and a checker's `CHANGES_REQUESTED`
too. A requirement change therefore deletes a block a person put on the change, and the runner dismisses a native
blocking review by itself.

**Design.** `github.dismiss_reviews(n, message, who=None, states=('APPROVED',))` and the fake take a `states` tuple
and dismiss only the reviews in those states; the default is approvals. `runner.py:704` passes `('APPROVED',)`, and T2
and T4 pass the same. The runner never dismisses a `CHANGES_REQUESTED` review. The `states=` argument stays in the signature, with `who=`,
so track C's `accept_advisory` can pass `states=('CHANGES_REQUESTED',)` for the one account whose block it releases. `flow.void_line(head)` (the owner's
records) is unchanged.

**Search for the same fault.** `grep -rn "dismiss_reviews" scripts --include=*.py` finds the runner's call, the
client's method, the fake and one more use in the page's review reset; the others name `who` and are the owner's own
commands.

**Acceptance tests** (`TheVoidDismissesApprovalsOnly`): a person's and a checker's requested changes survive a
requirement change (fails today); control: the approval of the old requirement is dismissed.

## T1: one resolved brief, shown to every role

**Today.** `flow.facts` computes `f['replies']` (every Goal and Acceptance section trusted people supplied, in order)
and `flow.card_problems` reads body plus replies. `prompting/build.py` appends the replies to the body it shows, so the
builder reads both an earlier answer and the later one that replaced it. `evidence.gather` does
`flow.sections(issue.get('body'))` and shows `(no Goal or Acceptance on the card)` when the body has none.
`flow.sections` starts a section at any `## Goal` line, including one inside a code fence.

**Design.**
- `brief.resolve(issue, replies)` returns `{'text', 'sections', 'sig', 'by'}`. `sections` is
  `flow.sections(body + '\n' + replies)`: a later section of the same name replaces an earlier one (the rule
  `card_problems` already reads). `text` is the body with its Goal and Acceptance sections replaced by the resolved ones,
  and, when a reply supplied one, a line "from replies by <login>". `by` names the logins. `sig` is T2's.
- `prompting/build.py` shows `f['brief']['text']` to every writing role, so the builder reads the same text the
  reviewers do (it lives in `prompting`, not in the core). `card_problems` reads `f['brief']['sections']`;
  `evidence.gather` builds its `spec` list from `f['brief']['sections']` for every review role. Nothing else shows the
  raw replies.
- `flow.sections` is fence-aware: a heading inside a ``` fence does not start a section, and fenced content under a real
  heading stays in that section (one tracked flag; one or two core lines). A reply that holds only a fenced heading
  supplies nothing. A fence never closed leaves the rest of the text fenced, which fails closed (the later sections are
  dropped from the brief); `card_problems` then says "an open code block" so the owner learns why and not only that a
  section is missing.
- Only people who may supply a section count, as today (`replied_sections`: write access, not an agent account).
- Data: no stored field in T1. Migration: none.

**Search for the same fault.** `grep -rn "issue.get('body')\|issue\['body'\]" scripts --include=*.py` finds the
places the card body is read. They sort into: the Goal and Acceptance (`build.py:147`, body and raw replies;
`evidence.py:91`, body only; `flow.py:128`, body and replies); marks that are not the brief (`flow.py:818,821,838,839`);
the paths the card names (`flow.named_files(body)` at `mergejob.py:702` and the `Paths it may change` line in
`notes.task_paths`: replies do not supply that line, and a trusted edit of it is in the signature); and the code map's
slice, ranked from the body's words (`agents.map_section`, `agents.py:109`, for the writing roles only: a Goal or an
Acceptance is not a path, so its slice is unchanged). `grep -rn "sections(" scripts --include=*.py` finds three readers
(`evidence.py:91`, `flow.py:128`, `flow.py:577`): all three move to the resolved sections.

**Acceptance tests** (`TheBriefTheReviewersJudgeBy`): every one of the seven review roles shows the Acceptance a trusted
reply supplied (fails today); body X, then a trusted reply Y, then Z: the builder's prompt and the checker's evidence
both show Z as current and the prompt does not show Y (fails today); a heading inside a fence in a reply supplies
nothing (fails today); fenced content under a real heading is kept (fails today); an unclosed fence is named as "an open code block" in the
card's problems (`AnOpenCodeBlockInACard`, fails today; control: a closed block says nothing of one); the reviewers are shown the must-not
and undo sections of the card (fails today); controls: the Acceptance in the body is shown; a stranger's reply
supplies nothing; two readings of the same card give the same replies.

## T2: a change of the brief after an approval voids it, in the runner and in the merge job

**Today.** An approval is bound to the pull request's head (a review of that commit, the owner's record for that
exact version). A reply never touches the head, so an approval given before it stands. The merge job never calls
`flow.decide` or `flow.facts` (only `runner.py:604,890` and `page.py:182` do): it lands from the reviews and the owner's
records by head, so a reply between the approval and the runner's next pass can still land.

**Design.**
- The brief's signature, `sig`, is the first twelve characters of a hash of the normal form of: the Goal, the
  Acceptance, the Must-not and the Undo sections of `sections`; the `Paths it may change:` line of the body; and the
  owner's answers to the card's questions (`questions.for_card`: they reach every role, so they are part of what the
  reviewers were shown). A mark, a comment or a title does not move it.
- The normal form applies to prose outside code fences and inline code only: trailing whitespace is stripped, one leading
  list marker (`^\s*(?:[-*+]|\d+[.)])\s+`) is dropped, blank-line runs and interior spaces are collapsed. Code content
  stays byte-exact; case and punctuation are kept. So whitespace, a bullet mark and a reply that repeats the acceptance
  word for word keep the approvals; a change to a fenced expected output voids.
- The record: a line of the runner's own, a comment on the card, `Factory brief: <sig> (<role>)`, written when the
  runner starts a run of any review role (`build_checker`, `reviewer`, `reviewer2`, `spec_checker`, `spec_reviewer`,
  `spec_reviewer2`, `plan_checker`). It works as the ledger does: the newest such line by the runner's account is what
  the reviewers were shown. It is not a field of the state comment, so deleting or editing the state comment does not
  reset it.
- One check, `brief.stale(comments, runner_login, current)`, returns the reason or ''. It is the only place the
  question is asked. The runner's decision calls it; the merge job calls it before it approves or merges
  (`mergejob.process`, next to the other refusals) and refuses with the same words.
- The decision: in `flow.decide`, for a card with a live pull request at the stages `gate`, `review` and the
  waiting-to-merge state, when the check answers, the card goes back through `reopen()` when its spec has landed (a
  moved brief is a changed requirement in effect: back to the review step, earlier approvals void, the note says the
  brief changed). The decision carries `void=[pr number]`: `runner.py:703-706` already withdraws that pull request's
  approvals (T17: approvals only) and writes `flow.void_line(head)`, the owner's records. The voiding is not invented
  again.
- With no line (a card from before the upgrade) the merge job lands as before, and the runner seeds the line from the
  current brief the first time it sees the card, with no void. The seeding and the queue's first rewrite of the card's
  body (T4) run in separate processes in no fixed order (the merge job calls `queue.run` at `mergejob.py:3428`, as
  `factory queue` does, and the runner ticks on its own), so the order must not matter: see "the upgrade voids nothing"
  under T4.
- The words on the card say what voided it. An owner's answer to a card's question after the approval voids it by
  design (the reviewers were shown the card without that answer), and the card says so: "an answer was added after the
  approval: it is checked again".
- The record cannot be taken away unseen: `flow.removed_record` gains one clause, "a card that had a brief line has
  none now", which parks the card for a person with the words it uses for a removed count.
- The same window exists today for `req_sig`: the merge job never compares the requirements a card was built under.
  The same check closes it: `brief.stale` also compares the stored `req_sig` with `plan.requirement_signature` (a git
  read, the merge job's own reading of main), and the merge job refuses with the requirement's words.
- The page and `status` say why a card went back ("the brief changed after it was approved: it is checked again").

**Search for the same fault.** What else lets an approval stand while what it approved changes? The approvals' keys
are read in `mergejob.carried`, `flow.review_state`, `runner.py:703` (the requirement void) and `decisions.py`'s
`version_of`. Each is keyed by head or by a state hash; the requirement void is the only one that voids on something
other than a commit, and it is the one this task reuses. The merge job's reading of main for the requirements is the
second gap and is closed by the same check. A body edit by a person with write access is a third way the brief
changes: `flow.outsiders` already stops the next agent for an outside editor; a trusted editor's change is the same
event as a trusted reply and is covered by `sig`.

**Acceptance tests.** `AnApprovalVoidedByAWordAfterIt`: after the building side approved, a trusted reply that changes
the Acceptance dismisses the approval, writes the void line on the card and sends the card to be checked again (fails
today); a trusted edit that widens the paths line does the same (fails today); controls: a stranger's reply leaves the
approval alone; a reply that says nothing of the brief does; a restatement (whitespace, a bullet mark, the same words)
does. `AFencedExpectedOutputThatChangesAfterTheApproval`: a changed expected output inside a fence voids (fails today).
`TheCardIsSentBackAtEveryStageItWaitsIn`: at the gate, in review and waiting to be merged, the decision goes through
`reopen()` and voids the pull request (fail today); a card with no line is not sent back; taking the line away parks the
card (fails today). `TheMergeJobAndAWordAfterTheApproval`: a reply after the reviews, a reply after the owner's record,
and a requirement changed on main after the approval each stop the merge (fail today); controls: an approved card with
no line is landed, with the reviews and with the owner's record. Written with the build, because the inbox fixture is
heavy and the sig does not exist yet: a test that an owner's answer to a card's question after the approval voids it.

## T3 and T4: one change: the signature covers what the card is built to, and the card says it

**Today.** `flow.requirements_changed` (`flow.py:1521`) compares each stored id with its line now, and adds the new
keys that start with `name:`; an id that is in the signature now and was not stored is in neither list.
`plan.TASK_FIELDS = ('goal', 'acceptance', 'paths')`: the task's `must_not`, `undo`, `depends` and `risk` are required
by `plan.task_problems` and `queue.validate` but are in no signature. `queue.card_body` writes goal, acceptance, reach
and paths only, once; the card's reviewers are shown Goal, Acceptance and Reach only (`evidence.SPEC_SECTIONS`). The
decision for a parked card writes the current signature, so a change made while the card waits is treated as seen.

**Design.**
- One function, `brief.changed(stored, current)`, answers what changed. It reports every key of the current signature that
  is not in the stored one, every stored key whose line is different, and every stored key that is absent now. For a
  stored signature with no `_v` (made before this change) it ignores only the fixed set of `task:` keys the version-2
  signature added (`must_not`, `undo`, `depends`, `risk`, `reach`), never an `R-<n>` or `name:` key.
- A requirement absent from the current signature is worded "R-2 is no longer assigned to this task", not "changed";
  one whose line is `gone` in the requirements file is "gone".
- The signed fields become `goal`, `acceptance`, `paths`, `must_not`, `undo`, `depends`, `risk` and `reach`. `risk` and
  `depends` are sorted before they are hashed, and `risk` is stored as the sorted list and compared as additions only:
  a risk the wave drops is no change to the signature (the label stays under T5, so the card neither reopens nor loses
  its approvals), a risk it adds is; `paths` are not (sorting them would change every card's hash at the
  upgrade and reopen every card; a control test pins today's hash). The fields that are not signed, because a change to
  them must not reopen a card: `title`, `size`, `requirements` (tracked by their own lines), and the identity,
  which is `id`, `key` and `wave` (`wave` is reclassified as identity: where a task is written is not what it is built
  to; the moved task is T16).
- Data: `req_sig` gets one extra entry, `'_v': '2'`. The runner replaces an old signature with the current one, `_v`
  included, only when nothing the old one does cover has changed (`runner.py:701`'s condition becomes "no `req_sig`, or
  one with no `_v` and nothing it covers changed"), so open cards do not all reopen at the upgrade.
- `queue.card_body` writes `## Must not change` and `## How it is undone`; `evidence.SPEC_SECTIONS` becomes
  `('goal', 'acceptance', 'reach', 'must not change', 'how it is undone')` (a tuple edit), so the reviewers see them;
  the card sections are signed on creation and regenerated on a change.
- An open card's body is never rewritten today. The decision: when a signed field of an open card's task changed, the
  queue rewrites the kit-written body from the wave task, in one place, `brief.body.rewrite(gh, card, task)`, called
  from the queue's pass. What trusted people replied stays in their comments and is kept (the brief of T1 adds it). The
  change note says that cards opened before the upgrade were built without the must-not and undo lines, and the
  queue's rewrite puts them into their bodies at the first pass.
- The upgrade voids nothing. The signature of T2 covers the must-not and undo sections, so the queue's first pass, which
  adds them to every open card, would move every card's signature; and the runner seeds a card's brief line the first
  time it sees it. They run in separate processes in no fixed order: seeded first and rewritten after, every open card
  would reopen and lose its approvals at the upgrade. So a rewrite that only adds the kit-written sections to a card
  whose signed task fields did not otherwise change re-seeds the brief line, in the same step and with no void: the
  upgrade case only, decided by comparing the task's signed fields with what the card's own sections say, and never
  for a real wave change (a changed signed field voids as T2 says). The tests `TheUpgradeVoidsNothing` run the
  queue's pass and the runner's tick in both orders and assert nothing is dismissed and no check runs again (they pass
  today and guard the build).
- Resume: the decision for a card that waits for a person does not replace `req_sig`. The note says the change was
  seen; the signature stays, and the first decision after the person resumes the card reopens it, as it would have had
  the card never waited. The same decision twice gives no second reopen once the signature is applied.
- Build order: track A goes before track C. Track C's served set must ignore `_v` and the `task:` keys; it calls
  `brief.changed`.

**Search for the same fault.** `grep -rn "requirement_signature\|\['reqs'\]\|get('reqs')" scripts --include=*.py`:
the signature is built in one place (`plan.requirement_signature`), kept in `runner.py:701` and read in
`flow.requirements_changed`; the `name:` keys are added in `runner.reqs_reader`. `grep -rn "TASK_FIELDS\|'must_not'\|
'undo'" scripts --include=*.py` finds the two uses of the fields that matter: `plan.py:328` and `plan.py:~515`.
`queue.card_body` and `plan.requirement_signature` are the only writers of what a card is built to
(`grep -rn "card_body(" scripts`: one definition, one use). The manifest the spec writer commits is read by `tasks`,
not the card, and carries `risk` (`flow.risk_problem`); its drift from the wave's `risk` is T5.

**Acceptance tests** (`ARequirementNewToTheCard`, `ARequirementTakenAwayOrChangedWhileTheCardWaits`,
`ASignatureFromBeforeTheUpgrade`, `TheSignatureOfATask`): a requirement newly assigned reopens the card (fails today);
an old signature and a requirement it does not know reopens it (fails today); a requirement no longer assigned is said
so (fails today); a requirement that changed while the card was parked reopens it when it is resumed (fails today); the
runner replaces an old signature when nothing it covers changed (fails today); a changed must-not, undo, risk and
dependency each change the signature (fail today); a risk the wave drops does not reopen the card (fails today; control:
one it adds does); the queue's card tells the builder the must-not and the undo (fails
today); a changed must-not on an open card reaches its body (fails today); controls: the same requirements leave the
card alone; a changed line reopens; a requirement taken away and one gone from the requirements file reopen; the same
decision twice gives no second reopen; an old signature and a changed old field reopens; an old signature with only the
new keys does not; a changed acceptance changes the signature; the editorial fields do not; a reordered risk or
dependency list does not; the hash of the paths is today's.

## T16: a task moved to another wave

**Today.** `queue.run` treats an open card whose marker (`Wave task: <wave>/<id>`) equals the task's `<wave>/<id>` as
already opened. A task moved to another wave file has a new marker, and the queue opens a second card for it (probed).
`requirements_changed` returns `[]` when the current signature is `None` (the task is in no wave file) whatever the
state holds.

**Design.** Ids are unique across waves (`queue.py:146`), so the card is found by the id, in one function,
`brief.task_key(marker)`, that every reader of the `Wave task: <wave>/<id>` line uses: `queue.opened`, the runner's
reader (`runner.py:224-225`, the requirement signature and the served set), the merge job (`mergejob.py:2877`) and the
page (`page.py:165`). A moved task whose card keeps the old key would otherwise lose its signature and its served set;
no reader is left to fail on the old key. (The alternative, the queue rewriting the marker line once when it sees the
move, is not taken: it edits a card's body for a bookkeeping line and leaves a window in which the readers disagree.)
`queue.run` treats an open card whose marker id (the part after the slash) equals the task id as already
opened, in any wave. `requirements_changed` treats a vanished task (the current signature `None` with a stored one) as
"moved or gone" and holds the card for a person with a note that says so, and that the owner's choices clear it (put the task back in a
wave, or close the card); a card with no stored signature is not held.
(Two lines of core; the matching is in `brief`.)

**Search for the same fault.** `grep -rn "queue.MARK\|opened(" scripts --include=*.py`: the marker is read in
`queue.opened`, `runner.reqs_reader`, `limits.py:44`, `inbox/store.py:95` and `mergejob.py:2877`; only `queue.opened`
decides whether a card exists.

**Acceptance tests** (`ATaskMovedToAnotherWave`): moving a task opens no second card (fails today); after a move the
runner's reader still finds the task's signature (fails today; the merge job's and the page's readers get the same test
with the build); a card whose task is
in no wave is held with a note (fails today); control: a card with no stored signature is not held for it.

## T5: the risk labels are add-only

**Today.** `queue.run` gives a card its labels once: `[cfg['label']] + t['risk']` in `gh.create_issue`. A wave file
that adds a risk to a task whose card is open changes nothing on the card.

**Design.** A review obligation, once on a card, is released by an owner and by nobody else (`mergejob.py:665`: "off
only by an owner"; `common.py:245`: labels only add review). So the step in `queue.run` is add-only:
`brief.labels.reconcile(gh, cfg, cards, by_key)` adds the task's risk labels the card lacks, and removes nothing. When
the wave no longer names a risk the card carries, the queue posts one note on the card ("the plan no longer names
risk/X; an owner removes the label to release its review"), once however many passes, and leaves the label. An owner's
removal releases the review in the runner (`flow.facts` `risky`) and in the merge job (`mergejob.risk_labels`) as
today. The note is the only new comment; there is no marker comment, no label-event reading and no second namespace.
A risk the wave newly names comes back after it was taken off (the plan wins): to release a review an owner takes the
label off after the wave stops naming it, and the note says so. Adding a risk to the wave also changes the T4
signature, so the card reopens and its approvals are void.

**Search for the same fault.** `grep -rn "risk_labels\|card_risk\|create_issue" scripts/sfk/queue.py scripts/sfk/flow.py
scripts/sfk/mergejob.py`: labels reach the card at one place (`queue.py` `create_issue`); they are read at
`flow.py:802-803` and `mergejob.py:606,2880`. `selfreport.open_card` and `inbox` open cards of their own with labels
fixed at opening. The manifest's `risk` list is unioned with the card's labels at merge, so a removed label with the
manifest still naming the risk stays risky (correct: the manifest is the landed word).

**Acceptance tests** (`TheRiskLabelsOfAnOpenCard`): a risk the wave adds later reaches the open card (fails today); a
risk the wave stops naming is said once on the card for an owner to act on (fails today); controls: a card opened with a
risk carries it; a risk the wave stops naming keeps its label; a label a person added survives; an owner's removal
releases the review in the runner and in the merge job.

## T11: four verdicts at most, and the park tells the truth about the builds

**Today.** The decision for a landed re-cut (`flow.py:1351`) is `fresh=True`. In the runner (`runner.py:713-728`) `fresh`
posts a reset of `fails` and `rounds` and pops `fails`, `rounds`, `other_build`, `simpler`, `simpler_cut`, `parked`,
`last_fail_line`, `trees` and `tried`. A card judged three rounds, re-cut by the machine and landed, gets three fresh
rounds and the other family's one run again: seven verdicts (3 + 3 + 1), counted end to end. The park's words come
from the counters that were just reset: after seven builds the card says "4 attempts used" (and, in a state a card
can reach, "1 attempts used"). `docs/HOW-IT-WORKS.md:305-306` and `docs/RUNNER.md` promise three review rounds, one
re-cut and the other family once: four.

**Design.**
- The decision for a re-cut the machine asked for says `fresh='attempts'`, with `other='build'` (the next builder run is
  the other family's one run, as the ladder already marks it). The runner resets `fails` (the narrowed task gets fresh
  attempts) and keeps `rounds`, so the other family's run is the fourth verdict, and a change request at that verdict
  ends in the park: three rounds, then one. Four. At `max_review_rounds` 2 it is three.
- The decision for a re-cut the owner asked for (`simpler`: `st.get('simpler')` is set when the re-cut lands, and is read
  before it is popped) says `fresh='all'`: today's reset, because it is the owner who grants a fresh set; the card keeps
  the larger count.
- The park's words count the builds made, not the counters that were reset: a counter `builds` that `fresh` never resets
  (written like the attempt lines), used by the "attempts used" sentence and by `choicewords.ran_words`, which also
  counts the tries made before the re-cut.
- Docs: `docs/HOW-IT-WORKS.md:305-306` ("three at most") is corrected to say what the code does, and `docs/RUNNER.md`
  gets a line saying a landed machine re-cut gives fresh attempts and not fresh review rounds, and that the owner's
  `simpler` gives both.
- Data and migration: `fresh` is a decision value; `builds` is a new counter that starts at the card's current count of
  attempts for a card already open. A card already past its landed re-cut keeps what it has (`recut_landed` is set).

**Search for the same fault.** `grep -rn "fresh=\|d.get('fresh')" scripts/sfk/*.py` finds one producer (`flow.py:1351`)
and one consumer (`runner.py:715`). `grep -rn "attempts used\|ran_words" scripts --include=*.py` finds the park words
(`flow.out_of_attempts`, `choicewords.ran_words`). `runner.release` resets what an owner's `more` or `simpler` changes:
those are the owner's, and stay.

**Acceptance tests** (`TheFreshRoundsOfARecut`, `TheVerdictsOnACardThatKeepsFailingReview`): the review rounds already
used are still used after the machine's re-cut lands, with a state a card can reach (three rejections: three rounds
and three attempts), and the attempts are fresh (fails today); the ordinary route and the defect route end after four
verdicts, and a card with two rounds after three (fail today: seven and five); the park says how many builds were made
(fails today); controls: the owner's `simpler` grants a fresh set of rounds and attempts; the re-cut runs once and the
card parks.

## T15: a runner that dies loses no review round (serious)

**Today.** A review round reaches the card's record only after the builder run that the rejection starts
(`runner.py:986-1004`); the write before the run carries only the one-shot flags (`ONE_SHOTS`, `runner.py:76`,
`781-793`). A runner that dies after the builder pushes loses the round, and the next pass starts the same rebuild:
thirty verdicts and no park when every rebuild dies.

**Design.** The decision's bumped review counters and its `failed_head` are written on the record before the agent
starts, in the same write that already carries the one-shot flags, and they are left out of the rise computed after the
run (so they are counted once). The write is keyed by head: the ledger line is `Factory count: rounds +1 <head>` (the
`LEDGER` pattern takes an optional head), written once per rejected head and skipped when the ledger already holds a
line for that head, so a crash between the ledger write and the state write cannot count the round twice after the
restart. Track C's P1 counts rounds from this ledger, written once per rejected head, so the format is shared: one
parser, `brief.rounds.ledger`, serves both, and the two tracks are built against the same line.
Track C counts the distinct heads in these lines and ignores `reset` lines, so there is no second counter. `flow.ledger`'s
pattern (`flow.py:158-162`, read as `key, what = m.groups()`) gains the optional head group, and a line with no head, as
every old line is, still sums: both are tested (`TheCountsOfTheLedger`, which pass today). The state rise is skipped when
`failed_head` already equals the head, so a tick that decides twice before the run cannot put the state comment above
the ledger, which `flow.removed_record` would read as a removed record. A test of one re-decide without a run is
written with the build (it needs the runner's pre-run write, which does not exist yet). The attempt line (`Factory attempt: ... +1 (..., started)`) stays where it is, and the
void of an attempt that counted for nothing is unchanged. A death after the push then leaves the round on the record.
Data: no new field.

**Search for the same fault.** `grep -rn "ONE_SHOTS" scripts --include=*.py` finds the one pre-run write; the counters
that rise only after a run are `fails`, `rounds` and the `more` counters.

**Acceptance tests** (`ARunnerThatDiesAfterTheBuilderPushed`): a builder that pushes and dies each time still parks the
card after four verdicts (fails today: thirty and no park).

## What the build must also do

- T17 lands first, then T2; T3 and T4 land as one change; the others in any order. Each task lands with its acceptance
  tests unmarked (the `expectedFailure` mark is removed in the same change that fixes the fault) and the controls kept.
- Each task has its own change note under `changes/`, in plain words; T4's says that cards opened before the upgrade
  were built without the must-not and undo lines; T5's that a risk the wave names comes back after it was taken off and
  how an owner releases a review.
- T4's migration and T2's seeding are tested on a state written by the code before the change (a stored signature with no
  `_v`, a card with no brief line): neither reopens nor voids anything.
- The package's ceiling is proposed in the change that opens it, with the counts above recounted, and the core's size is
  reported before the upload, as the rules ask.
