### Changed
- The test that kills every run of a card (`test_a_run_killed_after_launch_still_counts_and_the_loop_ends`) allows
  the runs that are given back as well as the attempts. A run that died with the computer is not an attempt, but only
  twice in a row: the third counts, so a task that keeps taking the computer down still ends with a person. The loop
  still ends and the count still reaches the limit; only the number of launches it allows rose by the two given back.
