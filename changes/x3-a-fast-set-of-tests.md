The full suite takes about fifteen minutes, so it was run after a merge and not before a push, and a red head was pushed
twice. The tests are now split by a marker: `python3 tests/fast.py` runs every test not marked slow on all the cores in
under three minutes (every attack test and one whole walk are in it), and the full run is unchanged. The contribution
rules say which to run when, and a test fails if an attack test is ever marked slow.
Each test module runs in a fresh process, and the tests that called another test's set-up by hand now put back what it
patched; before that a mock left behind by one module failed another at random. Five runs in a row pass in about 150
seconds, and the end of a run names the ten slowest files and each failing test with its file and worker.
