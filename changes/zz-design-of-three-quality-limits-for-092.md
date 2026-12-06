# Design and failing tests for three 0.9.2 quality limits (no product change)

- `docs/program/BUILD-0.9.2-Q.md` designs the three limits the owner chose: an acceptance line must name what decides it (refused on the spec side, a note on the plan side), each row of a table in a functional specification is its own requirement (with a migration that keeps the plan check and the queue quiet and does not reopen cards), and a name a spec cites is held to the code map's lookup where it has an answer.
- `tests/test_q092_limits.py` holds the failing tests (each marked with its known-issue id) and the controls that pass today.
