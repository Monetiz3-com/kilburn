# An agent's account is never the owner, checked where the approval is used

The config check that refuses an agent login in `owners` or `approval_accounts` ran only when the config loaded. The
merge job's approval rule (`missing_approvals`) now takes every agent login (`common.agent_logins`) out of the owner
set itself, so an agent's own review cannot count as the owner's approval whatever the config says. The record reader
already refused a record whose author is an agent login (`approvals.who_problem`); a test now holds that too.

Tests: `tests/test_audit_a4.py`, through the merge job with the load-time check switched off.
