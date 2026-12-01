# One reviewer account and two model families: one rule for the spec and the build stage (S-F4)

A risky card was accepted at the build stage (a check by the building side and a review by the planning side, from the
one reviewer account) and refused at the spec stage, which still demanded two reviewer accounts. The spec stage now
follows the same rule and says the same words when it refuses (`ONE_ACCOUNT_REFUSED`). Test:
`tests/test_attacks_sf4.py`, both stages through the runner.
