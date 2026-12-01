# The size of the core is a ceiling that may only fall

The stated size in CONTRIBUTING.md ("about 18,500 lines") was a figure the code kept passing. It is now a ceiling of
19,500 lines with a decision line recording who set it, when and why. The test (`tests/test_attacks_small.py`) fails
above the ceiling, and fails when the ceiling in CONTRIBUTING.md, the ceiling in the test and the decision line do not
all name the same number, so a raise is never a silent edit. A trimming pass lowers it.
