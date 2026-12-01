# No test waits for typing

A test run started by hand in a terminal could stop for good at a typed question ("To go on with this plan, type its
name"): every other run has no terminal, so the question got no answer at once, but in a terminal it waited for a
person. Found on a Mac. Every test process now reads an empty input when it is started in a terminal, as in any other
run, and a test with a terminal of its own proves it.
