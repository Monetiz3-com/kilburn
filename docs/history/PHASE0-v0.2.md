# Enforcement layer (Phase 0)

This is a record of 23 November 2026: the enforcement layer the kit's version 0.2 planned. It is kept as written and is not the current design; what is true now is in the [PRD](../program/PRD.md).

The kit encodes the cycle, the register, the lints and the skills. The parts that must sit in the agent runtime
itself, intercepting tool calls, are a separate enforcement layer. In the kit's first project they are
**provided by tools/factory Phase 0**, owned by that project's installer builder. This kit does not ship or
install them.

| Part | Register rows |
|---|---|
| Hooks: pre-post (stamp, trailer, leak scan, 3,000-character limit, PATCH guard on pinned ids), pre-push (open-PR check), pre-commit evidence scan, no-blocking-dialog, background-ampersand guard, send counter | A1, A3, C6, C7, E3, F8, G1, G3, H1, H4, J1, AD6, AD13 |
| `factory-order` skill and order gate (prerequisite verdicts on the exact head; the kit's `advance` enforces them for card moves: V3, V5) | AD11 |
| Order gate calls `factory.py tools-check <registry> --order <order> --repo . --extracted <tool>=<folder>` (one readback for EVERY tool in the workload's roster; without `--order` the command authorizes no launch) against the project's ONE canonical JSON registry (`tools_registry`, schema `tools_registry_schema`, rosters `tool_rosters`); no competing Markdown registry is installed | T1 |
| CI admission command (`FACTORY_ADMISSION_CMD`): reads the fresh shared commitments and prints a `factory-admission/v1` record for the exact run, which `factory.py ci-admit` checks | AD8, E3 |
| Authenticated producer of acceptance evidence (`factory.py accept --project <p> --kit-edition <sha>` run in the installation) and its revocation list | AD17 |
| Verdict command for the merge-eligibility workflow (`FACTORY_VERDICT_CMD`): re-reads every verdict live (`verdict-check` reads the whole live ledger for supersession) and writes `{role, verdict, head, base}` records to `$VERDICTS_OUT`; the coordinator re-dispatches the workflow ON THE DEFAULT BRANCH when a verdict is posted, edited or superseded, or the base moves. The owner requires the `factory-merge-eligible` commit status it publishes on the PR head, and protects `.github/workflows/` with owner review | C2, AD18 |
| `factory-post` skill and post tool (returns the posted id) | A1, J1 |
| Single-coordinator lock for chat seats (the kit's own `lock` covers card moves: V8) | A6, A12, AD12 |
| Lease: guard, stop by token (an emergency safety abort remains allowed), stale check, teardown, port release | F1, F2, F3, F6, AD15 |
| factory-verdict/v1 parser and merge check (`templates/verdict.md`). The kit's `verdict.py` is the reference and accepts both v1 fences (`factory-verdict` and the `json` fence of existing receipts); the project's graded parser runs the shared vectors `tests/vectors/verdict-v1.json` before activation (cross-parser run), so there is one contract | C2, L7 |

These rows show the owner "Enforcement layer (Phase 0)" in `REGISTER.md`, with UNKNOWN stages and UNMAPPED
controls until that layer publishes its own tests.

A project without such a layer can still run the kit: the CLI, the CI gate and the skills work alone. The
rows above stay open until a layer like this is installed.

The admission record the CI gate and the merge-eligibility workflow expect (all fields required; numbers finite
and not negative):

```json
{"schema": "factory-admission/v1", "head": "<40-hex>", "base": "<40-hex>", "workflow": "<github.workflow_ref>",
 "workflow_sha": "<GITHUB_WORKFLOW_SHA>", "run_id": "<GITHUB_RUN_ID>", "run_attempt": 1, "reservation": "<single-use reservation id>",
 "issued_at": "YYYY-MM-DDTHH:MM:SSZ", "pr_minutes_used": 0, "pr_minutes_requested": 161, "main_minutes_used": 10,
 "projected_usd": 120.5, "other_active_sequences": [], "retry": "infrastructure (attempt 2 only)"}
```

The record is one reservation for one run id, one attempt and one workflow edition (`workflow_sha`, the commit of
the running workflow file): `ci-admit` refuses another run's, another attempt's or another edition's record.
`pr_minutes_requested` must cover every minute the running workflow can use, admitted or not: `ci-admit` lists
every runner job with its runners, timeout and whether it can run before or without admission (the admission job
itself, the always-run aggregate, the post-review publish job, which also runs after a refusal), and requires the
sum (the heavy job once per `FACTORY_HEAVY_JOBS` entry). So the reservation already covers the failed-admission
and post-review costs of this run. The admission command consumes the reservation atomically in the project's own
store (the kit runs without secrets and keeps no shared state): it issues each reservation once, for one run id,
attempt and workflow edition, and counts every outstanding commitment (bootstrap, refused and post-review runs
included) in `pr_minutes_used` and `other_active_sequences`.

`ci_limits` in `.factory/config.json` on the base commit sets the allocation: `pr_job_minutes`,
`main_job_minutes`, `concurrent_sequences`, `projected_usd_below`. The kit ships it as `null`, which admits
nothing.
