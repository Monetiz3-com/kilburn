# The proof judges an area only by a runner that passes as it is

An area's own test runner is run on the clean area before any fault is planted; one that does not pass as it is (npm's
default test script, which always fails) is not used, and the project's test command judges the area.
