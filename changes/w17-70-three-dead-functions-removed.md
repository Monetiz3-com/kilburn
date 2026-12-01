# Three functions nothing called are gone

`agents.runtime` (the live one is `sandbox.runtime`), `Adapter.alive` (the live one is `common.alive`; the one test that
used it reads the process directly) and `approvals.review_counts` (already removed on the branch by the first-hour round,
d2ffc7b) had no caller in `scripts/`. `tests/test_w17_path_reading.py` (`NoDeadTwins`) fails if any of the three comes back
and checks that the live twins are still there. Lines before → after: see the push.
