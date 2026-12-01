### Added
- CI checks its own base (backlog P2). `factory init` writes `.factory/ci_base.py`; run it right after checkout
  with the run's read-only token (`templates/ci-base-steps.yml`). On a pull-request run it refreshes main from the
  remote and makes HEAD exactly the event's PR head merged onto that tip, rebuilding any other checkout (a stale
  `refs/pull/N/merge`, a divergent base, another head, the head alone) in the same run. The run then tests what would
  land, instead of showing a false red that sends a builder to push again. It fails, never passing unchecked, when
  a pull-request run has no readable event file, main cannot be refreshed (a cached ref is reported as an unverified base), a shallow checkout cannot be deepened,
  the head is missing, the checkout is dirty, or the head conflicts with main (then it says to merge main in). It
  refuses `pull_request_target`, whose checkout has write access, so PR code is never merged into it. The kit's own
  CI runs the step in every job.
