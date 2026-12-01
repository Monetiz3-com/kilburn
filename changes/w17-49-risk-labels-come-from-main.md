# `risk_labels` is a setting the merge job takes from main

The merge job counts a card's risk by `risk_labels`, but the key was not in `RULE_KEYS`, so a local `[]` made the machine
count no label as risky while `risk_policy` stayed pinned to main. It is now read from main like every rule it judges by.
`tests/test_w17_path_reading.py` (`TheRiskLabelsComeFromMain`): a local empty list is replaced by main's, and a list on
main that is not a list is refused. Removing `'risk_labels'` from `RULE_KEYS` fails the first. Lines before → after:
20,847 → 20,848.

Round 2: a second test goes through the whole pass (`Project.run`): a card labelled `risk/spend` makes its spec a risky one (the contract's full sections are required) even when the local file says `risk_labels: []`. Removing `'risk_labels'` from `RULE_KEYS` fails both tests.
