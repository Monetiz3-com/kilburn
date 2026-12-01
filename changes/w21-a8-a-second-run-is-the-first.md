### Fixed
- A second run of a project's command now runs as the first did. The hidden checks get the names in `gate_env` and the
  run's own home like every other graded command (one function, `graded_env`, gives the environment of them all). Set-up's
  proof of the gate runs each command through the same function the grade uses, so the names in `gate_env` and the
  gate's time limit are the same, and it runs `grade_setup_cmd` and `fast_check_cmd` first as a grade begins, also for a
  project with several gates (before, their set-up was skipped and a gate that needs the install failed the proof).
