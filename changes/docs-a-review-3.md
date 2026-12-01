### Changed
- The practice sentence appears once in the README and once in `docs/FIRST_HOUR.md`: the paragraph beside it no longer
  repeats it. This follows a ruling of the coordinator (a test must not hold a duplicate in place), not a loosening:
  `tests/test_w16_b5_wording.py` still pins the exact sentence and the exact paragraph beside it, and now also holds
  that the sentence is there only once; `tests/test_documents.py` holds the exact sentence in the first-hour guide.
- API keys have one home, the README's section on practice mode and real mode: practice mode runs on the
  subscriptions with no API keys; real mode today needs two on the runner; running real mode on subscriptions is
  being built. The other documents link there.
- Hidden checks run wherever `hidden_checks_dir` is set: set-up sets it for a cloud checks machine, where the folder
  must exist, and leaves it unset on the owner's computer.
- The README says staging needs a staging command and rollback a rollback command.
- `docs/HOW_IT_WORKS.md` is renamed `docs/RUNNER.md`, so it is not mistaken for `docs/HOW-IT-WORKS.md`; links fixed.
- The v0.3 README kept in `docs/history/` links the renamed file at its new name.
- After real mode on the subscriptions landed: the README's practice paragraph says real mode's container keeps your
  GitHub sign-in and the approval folder out of view (its own model tool's sign-in is in it, as the next paragraph
  says); the long form's glossary and the PRD say the same, and API keys through the relay are an option.
