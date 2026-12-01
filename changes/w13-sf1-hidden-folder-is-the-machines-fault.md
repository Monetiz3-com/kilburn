# A missing hidden-check folder is the machine's fault, not the builder's (S-F1)

When the machine's folder of hidden checks is missing or cannot be read, the grade is "not run" (a pending status, as
for a red main or services that do not start): no attempt is used, there is no re-cut and no other model, and the page
says in three sentences what happened, that no card is blamed, and what to restore. Before, every build was graded as
failed on it (three builds, the re-cut, then the park). The planted-fault proof reads the same as "hidden checks did
not run". Test: `tests/test_attacks_sf1.py`, through the runner and a machine pass.
