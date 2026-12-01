### Fixed
- The runner's check reading no longer shows red for a run that no longer decides anything. A cancelled check run
  is no result (pending), never a failure. When a newer GitHub Actions run of the same workflow replaced an older one
  on the same commit, the older run's jobs (including ones that failed only because their siblings were cancelled)
  are skipped. The runner reads the commit's Actions runs for this; when it cannot, it reads the checks as before.
  Found on a real project, where a superseded run showed red while its replacement went green.
- The current Actions run of each workflow now decides with its own outcome, so a head no longer goes green on
  unrelated checks while that run failed, timed out or was cancelled before any of its jobs showed: failed or timed
  out is red, cancelled or no result is pending, and it is green only when it succeeded with its own jobs shown. A
  re-run is a new attempt in the same check suite; non-green jobs from its earlier attempt no longer count once it
  starts, while green ones still do ("Re-run failed jobs" keeps them), so a required check naming one is not stuck.
