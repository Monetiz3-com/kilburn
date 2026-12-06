# An upload requires its lint; the checks workflow's test jobs do not

The rule that refuses a run with no ruff now holds in an upload's checks only (tests/push.py says so), not in the
checks workflow, whose test jobs have no ruff and whose own job runs the lint. Without this, every test job of the
workflow would have failed for want of a tool it does not need. The kit's own rerun of the tests gets its package,
`scripts/rerun/` (ceiling 450 lines).
