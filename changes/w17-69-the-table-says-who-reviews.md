# The runner asks for the reviews the table gives, as the merge job does

`flow.review_need` asked for the second reviewer account on every card that carried a risk label, while the merge job
reads `risk_policy` row by row: a `spend` card is the owner's alone. The runner and the page therefore asked for a review
the machine did not need. The runner now takes the second account only where the table (or the merge job's own report)
says `two`. `tests/test_w17_path_reading.py` (`RunnerAndMachineAskTheSameReviewers`): a spend card needs one reviewer and
the owner, a security card still needs both accounts. Removing the change fails the first. `docs/SETTINGS.md` says it.
(The one-account refusal in `flow.py` for a risky card with a single reviewer account is untouched: it is the stricter
side and is the settings family's.) Lines before → after: 20,929 → 20,929.

Round 2: a test through `runner.tick` (`TheRunnerStepAsksWhatTheTableGives`): a spend card runs no second spec reviewer and
waits for the owner; a security card runs it. With `f['risky'] or` put back the spend test fails.
