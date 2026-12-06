# An upload never closes with its lint unrun

The closing checks of the test runner passed an upload from a computer with no ruff, with one line saying the lint was
not run, so five commits reached the working branch with a line over the length limit. A run with no ruff is now
refused and told the version the checks workflow pins; only the non-root pass, whose lint the pass as root of the same
upload runs, says so and goes on.
