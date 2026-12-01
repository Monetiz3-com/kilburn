# The factory cycle

This is a record of 23 November 2026: the route work took in the kit's version 0.2, written for the project it came from. It is kept as written and is not the current design; what is true now is in the [PRD](../program/PRD.md).

Version: v2

This is the route a piece of work takes from an idea in the PRD to merged code, and the rules that stop that route
from looping or stalling. It is the official route adopted by the kit's first project, recorded there as ledger comments (the route, an
addendum, two rulings and the verdict format); their ids are left out here, and adopters record their own. Every rule below is a row in
[REGISTER.md](REGISTER-v0.2.md) with a negative and a positive test.

The route applies to cards opened after adoption. Cards already in flight finish on their recorded route, with no
restart, rebase or review reset.

## Roles

The kit names roles, not people or tools. Map them to your seats with `roles` in `.factory/config.json`, for example
`{"roles": {"Spec owner": "PRD lead"}}`.

Every project runs on two models of different families, set in `models`. The PRIMARY model (GPT or Claude) owns the
brief and every approval: Spec owner (brief, PRD, tasks), R1 (approves specs, reviews all code), CTO (intake,
routine merges) and R2 (second reviewer for security, access and database). The SECONDARY model writes and builds:
Spec writer, Spec architect (reviews the spec first and answers builders; an answer never counts as review),
Coordinator and Builder. No model approves its own model's work. `factory.py models` prints the bindings. The route
fixes them, so a project cannot rebind a role; only each role's runtime is chosen (`role_runtimes`).

## The card conveyor

Each card is a GitHub issue labelled `factory` with exactly one `stage/` label; the label is the only state, so any
seat resumes after a restart. `factory.py run` (the `factory` skill's `/factory run`, `/factory run <n>`) lists
every card with its holder, model and step; `advance` moves a card one legal step and refuses anything else;
`status` is the board; `idle` alarms on cards held past `idle_minutes`; `lock` keeps one coordinator.

| Stage | Holder | Moves on when | Side exits |
|---|---|---|---|
| intake | CTO | worth building; risk, area and owner labels set | needs-info (one question to the author), rejected (one line why) |
| needs-info | Owner | the question is answered | |
| task | Spec owner (P) | PRD row written | |
| spec | Spec writer (S) | contract lines Acceptance, Paths, Off-switch and Sources; each source resolved at its edition (`path@<commit>`; issue and link sources wait for the source-readback adapter) | |
| spec-review | Spec architect (S) | its PASS, all findings in round 1 | spec (CHANGES) |
| spec-return | Spec owner (P) | taken back into the PRD | spec |
| spec-approval | R1 (P) | PASS from R1, plus R2 for risky work, on this card and its exact spec edition | spec |
| cto-queue | CTO (P) | the CTO queues the same approved edition (step 7) | spec, rejected |
| queued | Coordinator (S, lock) | sent to a builder holding at most 2 cards | |
| building | Builder (S) | draft PR open early, pushed; the PR closes this card only and stays inside its Paths | |
| gate | factory-gate in GitHub | green on the exact head | building (red: the builder gets the log) |
| review | R1 (P) | a primary PASS on the exact head in every lane: code; UX and UI for `area/ui`; security (R2) for risky or unknown risk | building (CHANGES in round 1: same builder, one combined fix), ruling (CHANGES in round 2) |
| ruling | CTO (P) | the CTO scopes one final corrective; no automatic third round | rejected |
| passed | Coordinator (S, lock) | collected for merge | |
| merge-approval | CTO (P), or the Owner for `owner/` cards | merged; the task page and PRD row are in the main commit (`--main`) | building |
| merged | Spec owner (P) | PRD row says Merged yes | |
| done, rejected | | | |

`run --dispatch` starts headless turns (`claude -p`, `codex exec`) only for roles in `dispatch.enabled_roles`, one
per role, within `max_minutes_per_run`, and records minutes and cost on the card. Web-only seats get `bundle`.
[LEARNINGS.md](LEARNINGS-v0.2.md) maps every learning to the register rows that prove it.

| Role | Does | First project's seat |
|---|---|---|
| Spec owner | Owns the PRD and the task list; approves and merges contracts; reconciles status | Master PRD |
| Spec writer | Drafts the task contract as one git change | Claude PRD |
| R1 | Architecture review of the contract, and code review | Architect |
| R2 | Independent risk review for access, security, database, CI-cost and normative changes | Reviewer 2 |
| CTO | Picks and orders cards; owns budget, landing order and convergence rulings | CTO |
| Coordinator | Relays orders and handles exceptions; owns sweeps and the health page | Claude coordinator |
| Builder | Builds one card against the contract on main | Claude builders |
| Operator | Meets cloud, DNS, paid-seat, credential or human needs | Operator lane |
| Owner | Holds the standing yes for merges and every boundary no rule may cross | Owner |

## The route

```mermaid
flowchart LR
  subgraph Spec
    S1[1 Spec owner lists task] --> S2[2 Spec writer drafts contract]
    S2 --> S3[3 R1 reviews once]
    S3 --> S4[4 Spec owner merges]
  end
  subgraph Build
    B5[5 CTO orders card] --> B6[6 Coordinator relays]
    B6 --> B7[7 Builder builds; CI green]
    B7 --> B8[8 Risk-routed review]
    B8 --> B9[9 Merge under standing yes]
  end
  subgraph Close
    C10[10 Ledger informs CTO] --> C11[11 Spec owner reconciles]
  end
  S4 --> B5
  B5 -. operator need .-> OP[Operator lane]
  B8 -. defect against contract .-> B7
  B8 -. new scope .-> NEW[New card]
  B7 -. contract must change .-> S2
  B9 --> C10
```

Each hand-off has one sender and carries an artifact: a full commit sha, a ledger id or a git path. A chat
message or pasted text is not a hand-off (`factory.py handoff`, L1).

| Step | Who | Hands over | Blocking check |
|---|---|---|---|
| 1 | Spec owner writes or changes the PRD and task list in git | git path of the task on main | task listed on main |
| 2 | Spec writer drafts the contract: at most 2 rendered pages, one git change | commit sha | `contract-lint`; one writer (L2) |
| 3 | R1 reviews once: all findings in round 1, at most 2 rounds, then a CTO convergence ruling. R2 joins for access, security, database or CI-cost implications | verdict id | no round limit approves (L7, L8) |
| 4 | Spec owner approves and merges. Main holds the one current rule; nobody retypes it | merge sha | contract on main (pattern a, AD5) |
| 5 | CTO orders the card with scope, budget and test slot. Cloud, DNS, paid-seat, credential or human needs go to the operator lane, never to a builder | order id | `card-check`, `card-conflicts` (pattern d, P1-P4) |
| 6 | Coordinator relays the order to the builder | relay citing the order id | id was returned by a post (A1) |
| 7 | Builder builds against the contract on main only. A draft PR opens once executable contract tests exist. The CI gate must be green | draft PR head sha | gate green on the exact head (E4, AD2, AD18) |
| 8 | Independent review scaled to risk: routine docs, test or wording changes get one reviewer and a lighter model; security, database, CI/spend or normative changes get R1 plus R2. Code review runs after CI, never instead of it | factory-verdict/v1 id | `reviewers` (AD10) |
| 9 | Merge under the owner's standing yes, after the required PASS and exact green CI, on current main (or an independently verified exact composition with main), in the CTO's landing order | merge sha | `merge_problems` (P6) |
| 10 | The ledger informs the CTO | ledger id | |
| 11 | Spec owner updates the PRD and task status from what actually merged | status commit | done = merged (AD1) |

## Loop prevention

- **One writer, one approver.** A contract change has one author. If the writer is unavailable, record the wait and
  ask for a named temporary writer; never add a second author (L2).
- **The pinned version rules.** An order pins the contract version. A later version applies to new orders. If a
  card truly needs the change, it returns to spec and needs a new order (L3, AD14).
- **Defect or new scope.** A finding that the current contract or a standing safety rule is unmet stays a blocking
  defect on this card. New scope becomes a new card. Real defects found later are never suppressed (L4).
- **No rules mid-card.** A reviewer cannot add a rule mid-card. A finding blocks only on the pinned contract or a
  standing safety rule; otherwise the contract is amended first, or the finding becomes a new card (L5).
- **Bounces.** The third bounce between builder and reviewer raises a CTO alarm (L6).
- **Rounds.** Round 1 lists every known finding. After round 2, unresolved findings go to the CTO. No round limit
  approves anything (L7).

## Anti-stall

The factory's own gates must not become new stuck points.

- **Every gate has an owner, a time limit and an escalation** to a CTO ruling. No gate holds indefinitely (S1).
  Timeouts escalate; they never grant authority (S2).
- **Defaults.** Coordinator acknowledgement within 30 minutes (S9). Each author or reviewer posts a progress or
  blocker receipt after 2 active hours (S10). CTO convergence within 2 active hours of escalation (S11). A missing
  estimate gets an estimate or blocker receipt, not assumed delivery. Each card names these owners, its timebox
  and its next escalation (S13). Waits are recorded apart from active work (S12).
- **What fails closed.** The "only leaks, spend, merge and credentials fail closed" rule covers administrative
  hooks only. Security, access, tenant isolation, required real-database controls, handling restrictions and
  exact-candidate acceptance stay closed. Unknown authority never becomes advisory. Formatting, length and
  convenience checks warn and may use a recorded override (S3); `contract-lint --override` and `scan-diff
  --override` note a valid record on the warning and never waive a closed class.
- **Break-glass.** A defective administrative hook may be bypassed with a record of actor, reason, scope,
  evidence and expiry, reconciled afterwards. It never bypasses independent review, required security evidence,
  budget, credentials, or partner or owner boundaries. Never fabricate a PASS or erase history (S4).
- **Rule budget.** Each skill stays under about one page (S5). A new rule replaces or merges an old one, or cites its
  failure receipt or authority (S6). A process rule without a proving test is reviewed for removal (S7). A gate
  that blocks 3 times with no real defect is reviewed for removal (S8). Length and removal rules are presentation
  and process targets: they never delete product or security requirements.

## Landing the work (addendum)

- **Land, never local.** Every change ends with `factory.py land -m "..."`: commit, leak scan, push without force,
  remote read-back. `unlanded` and the status page alarm on anything only on one machine. `pipeline test` and
  `pipeline deploy` run only on landed commits, in a clean checkout, with results kept in git
  (`refs/notes/factory`); deploy needs a recorded PASS on the deploy branch. See the v0.2 `docs/USAGE.md` (in git history).
- **Done means merged** (AD1). A graded receipt or a green run is not done.
- **Early PR** (AD2). Once executable contract tests exist, the builder opens a draft PR through the normal
  leak, access and trigger preflight. A draft is not approval or merge authority.
- **Unpushed-work alarm** (AD3). A builder records finished work at its exact head with `mark-finished`. Two hours
  later, unless an open or merged PR carries that branch and head (an old PR for a reused branch does not count), an
  alarm names the branch, head, blocker and owner; an unreadable PR list is itself an alarm. It never pushes for you.
- **WIP 2** (AD4, P2). At most two open execution cards per builder for new starts. Existing excess is finished or
  reassigned openly; no new start meanwhile.
- **One rule location** (AD5). A rule lives in the contract on main, changed by one PR. Copy, match and pin apply
  only to cards already in flight.
- **Short posts** (AD6). Status and receipt posts stay under 3,000 characters and link the detail.
- **Heavy tests in CI** (AD7, P5). CI runners are the default, in parallel up to the limit. The local lease is an
  exception for a named workload CI cannot run yet. Normal stops are lease-owned; an emergency safety abort
  remains allowed per a ledger comment.
- **CI budget** (AD8). Each run is admitted on a fresh record bound to its exact head, base, workflow and attempt,
  within the project's own allocation (`ci_limits`, read from the base commit). The first project's allocation is
  set there, in summed job-minutes for pull requests and for main and a number of concurrent sequences. A product
  failure needs a new head, not a retry. Unknown spend stops the launch. The kit itself grants no spending
  authority: with no allocation configured, nothing is admitted.
- **Labels, not relays** (AD9). Routine moves are queue labels and transitions; seats pull from one queue. The
  coordinator relays only exceptions, escalations, owner decisions and orders, and writes the hand-over note before
  65% context.
- **Risk-routed review** (AD10). Lighter review never means weaker acceptance. No model, account or spend change is
  activated silently.
- **Slip fixes** (AD11-AD15). The order gate checks prerequisite verdicts; one coordinator holds the lock; posts
  carry a clock stamp within 2 minutes; a rule binds new orders only; normal stops go through the lease script
  (an emergency safety abort remains allowed).
- **Health page** (AD16). The coordinator republishes `factory.py health REGISTER.md` after every sweep and at
  least every 2 hours, with every register row's state.
- **Nothing is fixed until installed** (AD17). A row is fixed only when it is installed and acceptance evidence
  (`factory.py accept`, run in the installation for this project and kit edition) shows both its named controls
  passed for this exact register, every stage is yes and the evidence is not revoked. Receipt text credits nothing.
- **Untrusted code stays unprivileged** (AD18). PR CI uses `pull_request`, a read-only token, no secrets and no
  stored credentials; every kit check, the spec checks included, runs the base commit's checker over the
  candidate's inputs. `factory-gate` is the mechanical pre-review check over the exact tested merge commit (head on
  base, checked by `ci-composition`); it never waits for a verdict. `factory-merge-eligible` is dispatched on the
  default branch after review, reads only the base commit, and publishes a commit status on the exact PR head. It
  passes only when the gate's run succeeded on that head with its composition on the CURRENT base and merge tree,
  the PR changes no workflow, and every required reviewer passed that exact head and base.
- **Shared tools are bytes, not places** (T1). A project has ONE canonical JSON tools registry binding each tool's
  edition, tree, manifest, file digests, owner, shared resource, grade and cutover. A run order covers its
  workload's whole roster and reads back the edition and registered resource. Extraction stages the edition's exact
  bytes with launch modes and a receipt; the copy and its environment are re-checked before use. The kit is the
  portable checker; it installs no registry of its own.

## Many builders in parallel

- **By component** (P1). Builders are assigned by component; each card names one builder.
- **WIP 2 per builder** (P2).
- **Owned paths** (P3). Each card declares the paths it owns. The order gate refuses a card whose paths overlap an
  open card's.
- **Cross-builder dependencies** (P4). Declared on the card. A shared interface or fixture lands first as its own
  card (a ledger comment item 1).
- **Heavy tests in parallel in CI** (P5), within the CI budget.
- **Landing** (P6). Green on current main before merge, or an independently verified exact composition with main
  (same tree, green CI) instead of a rebase; when several are ready, the CTO's landing order decides.
