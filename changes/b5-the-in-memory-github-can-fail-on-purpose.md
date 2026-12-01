# The tests' in-memory GitHub can fail on purpose, lag and count

`FakeGitHub.fail(method, error, times, after, skip, when)` makes a call answer with a 5xx, a 429, a 404 or a refusal, or,
with `after`, make the change and lose the reply. `lag(method)` makes the next read show what it showed before a write.
`count_calls()` counts the calls the kit makes. `tests/test_w21_github_faults.py` drives the kit through them: the landing
with a lost reply, the status, review and listing reads and writes of a machine pass, the opening of a card, the status page
issue and a plan pull request, the runner's attempt write, a listing behind a landing, the `gh` transport's own reading of
5xx, 429, a secondary limit and a 404 (a read is tried three times, a write once), and the calls a tick makes for ten and a
hundred cards.
