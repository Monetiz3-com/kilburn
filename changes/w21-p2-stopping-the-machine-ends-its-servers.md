Stopping the checks machine ends the servers it started

`factory machine` (one pass or the loop) now stops its servers when it is interrupted or terminated in the middle of a
grade, as the runner stops its agents: before, a terminate signal left a test server running.
