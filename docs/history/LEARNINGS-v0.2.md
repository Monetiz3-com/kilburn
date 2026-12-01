# Learnings coverage

This is a record of 23 November 2026: how the kit's version 0.2 covered the first project's learnings. It is kept as written and is not the current design; what is true now is in the [PRD](../program/PRD.md).

Every learning from the first project's mistake tracker, error list and owner flow (21 Nov) maps here to the kit
mechanism that answers it and the register rows that prove it. `tests/test_learnings.py` keeps this honest:
every row names at least one register row, every named row exists, and a row marked **kit** names only rows
with `Tested` yes (both controls named and present). A row marked **host** belongs to the enforcement layer the
project runs around its agents ([PHASE0.md](PHASE0-v0.2.md)); the kit cannot enforce it from inside a script.

The owner's acceptance list L01-L40 (PR15 a ledger comment) is bound row by row in
`coverage/learnings.json` (v0.2, in git history): enforcing file::symbol, a CLI check, negative and positive
tests, owner role and K card, with every part the kit cannot yet enforce declared MISSING or UNSUPPORTED.
`factory.py coverage check` validates it; `factory.py coverage run --head <sha> --out <file>` runs the tests and
records the readings; `factory.py coverage render --evidence <file>` prints the table and refuses stale,
wrong-source or claimed-green evidence. The manifest never stores a reading.

The owner's code-first fixes of 22 Nov are rows F1-F4 of the same manifest: code first, review by risk, two fix
rounds, and health readings from git (`scripts/factorykit/codefirst.py`). The five root causes in the tracker are
measured by `factory.py measure` (`scripts/factorykit/rootcauses.py`) on every status page.

A learning is answered only when its rows reach *fixed* in an installation (`factory.py health REGISTER.md`):
installed, and acceptance evidence shows both controls passed on real work.

| Id | Learning | Kit mechanism | Register rows | Layer |
|---|---|---|---|---|
| LN1 | Work does not land: done must mean merged | `merged` to `done` needs Merged yes in the Master PRD; `mark-finished` and `landing` | V7, AD3 | kit |
| LN2 | Draft pull requests open early | `cycle.draft_pr_due`; `factory-build` skill | AD2 | kit |
| LN3 | Alarm after 2 hours of unpushed finished work | `landing` (`unpushed_hours`) | AD3 | kit |
| LN4 | Each builder holds at most 2 cards | `card-conflicts` (WIP 2) | AD4, P2 | kit |
| LN5 | Short specs; the full ruling chain only for security, access and database | `contract-lint` (2 pages); spec review routed by risk | AD5, L8, V3 | kit |
| LN6 | Ledger entries over 3,000 characters: none | `lint-post` (`post_max_chars`) | C7 | kit |
| LN7 | One combined fix per review round | verdict rounds: all findings in round 1 | C2 | kit |
| LN8 | Heavy tests and a real-database test run in GitHub, not on one laptop | `gate.yml` with loopback PostgreSQL; gate stage on the card | AD7, V4 | kit |
| LN9 | Whole-repository format and quick checks before review, not named files only | the gate runs every configured check on the whole repository | F4, E4, V4 | kit |
| LN10 | GitHub's own cap is the spend limit | `ci_limits` set to the project's GitHub budget; nothing admitted without one | AD8 | kit |
| LN11 | A script moves the cards, not chats relaying | `stage/` labels, `run`, `advance`, `--dispatch`, the `factory` skill | V1, V2, M3 | kit |
| LN12 | Alarm after 30 idle minutes | `idle` (`idle_minutes`) | V9 | kit |
| LN13 | Only one coordinator at a time | `lock acquire` for every coordinator move | V8 | kit |
| LN14 | Review by risk; security, access and database keep both reviewers | review lanes; `cycle.required_reviewers` | V5, AD10, L8 | kit |
| LN15 | No model approves its own model's work; a builder's questions never count as review | `models`: primary reviews, secondary writes and builds | M1, V5 | kit |
| LN16 | The Owner decides partner, spend, install, seats and credentials | `owner/` cards merge only on the Owner's move | V6 | kit |
| LN17 | Nothing runs without its required reviews | spec and review moves need passing verdicts of the right family | V3, V5, L8 | kit |
| LN18 | Every post scanned for names, paths and hostnames | `scan`, `scan-diff`, `lint-post` | G1, G2, G3 | kit |
| LN19 | A mistake is fixed only once its check proves it on real work | register state from acceptance evidence only | AD17 | kit |
| LN20 | A verdict was missed and chased twice | `sweep` lists every new entry since the last seen | B1, B2 | kit |
| LN21 | A release was relayed just before it changed | re-read live right before relaying | A4 | kit |
| LN22 | Weekly usage plan: pause routine above 70% before mid-week; keep 20% | `usage` | H2 | kit |
| LN23 | Restart a seat before its context is three-quarters full | `context` (60/65/75%) | H3 | kit |
| LN24 | The Master PRD fell behind the decisions | task page required; done needs the PRD row | E2, V7 | kit |
| LN25 | A new rule crossed a run that had started; it carries on under its original order | rules apply to new cards only | L5 | host |
| LN26 | Every stated time is read from the clock | scripts use `common.now()`; chat-typed times need the post hook | J1, AD13 | host |
| LN27 | Never ask a builder to stop a running test by message | lease stop by token only; `factory` skill rule | AD15, F3 | host |
| LN28 | Cross-chat send limit: switch to GitHub at 15 of 20 | send counter hook | H1 | host |
| LN29 | Read your own address from the app before giving it out | host app identity; the conveyor needs no chat addresses | A6, A7 | host |
| LN30 | No blocking question dialogs | no-blocking-dialog hook | H4 | host |
| LN31 | Cost and time per card visible; human calls in one column | dispatch records minutes and USD; `status` board | V10 | kit |
