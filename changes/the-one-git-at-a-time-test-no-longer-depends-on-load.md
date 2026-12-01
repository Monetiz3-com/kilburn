The test that four cards never run two git commands at once no longer fails on a slow computer.

### Fixed
- Its barrier, which holds the four agents together to prove they run in parallel, waited 20 seconds; the cards' git steps
  take turns, so under load they took longer and the barrier broke. It now waits up to 10 minutes, a bound for a hang
  only. The check that never two git commands overlap is unchanged.
