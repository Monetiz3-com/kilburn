No test may wait for real. The release's read-back (a bounded wait for the running version to show the deployed one) asks
again after a pause, and a test of the page that reached it with the real `time.sleep` stood still for ten real minutes:
every push that ran that file timed out. The fault was found by a push (the coordinator's, twice, and a writer's), and it
was mine: the read-back change did not look for the tests that reach it. `tests/_paths.py` now puts a pause that raises
(`WaitedForReal`, not an `Exception`, so a step that catches errors does not swallow it) in place of `sfk.release.pause`
for every test, and the tests of the wait put their own clock there (`tests/test_no_real_wait.py`). The three tests found
in that way are the page's S19 class, which the coordinator had already fixed the same way.
