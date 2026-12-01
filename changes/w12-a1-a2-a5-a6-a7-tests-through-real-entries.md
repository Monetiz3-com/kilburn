# Wave 12 audit: tests through the real entries, and the owner's records voided with the reviews

Tests that fail when the guarded code is removed, each through the runner step, the machine pass or the queue:
the other family's one try given back after a wait (`tests/test_audit_a1.py`), a wave file on a branch opens no card
(`tests/test_audit_a2.py`), the same failure twice goes to the re-cut with no third run (`tests/test_audit_a6.py`), and
a usage-limit or sign-in wait never counts however many there are (`tests/test_audit_a7.py`).

One change in code (T14): a requirement that changes now voids the owner's records for the card's version as well as
its reviews. The runner posts `Factory void: <head> ...` on the card where it dismisses the reviews, and the merge job
reads it (only the runner's own comments count) and ignores the owner's records for that head, so the void reaches a
machine on another computer. The re-opening of a card now names its open pull request even when no review stands on the
current head, so a record for that head is voided too. Test: `tests/test_audit_a5.py`, with the runner and the machine
on separate ledgers.

In the tests that run the runner and the machine together (the walk, `test_e2e`, `test_decisions`, `test_example`, the
A5 and A6 tests) the runner now has an applied ledger of its own, and in the walk, `test_e2e` and the A5 and A6 tests a
clone of its own as well: in real use they are two computers. The approval records folder stays shared, as the page
writes it.
