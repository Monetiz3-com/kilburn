# Init writes no workflow and no schedule, tested again after the removal of the workflow templates

The test that guarded "init writes no schedule" went with the feature it named, and the one that replaced it looked in a
folder that no longer exists. `tests/test_attacks_h5.py` now runs `setup.plan_init` and `setup.init` from an empty
folder, a configured one and an existing project that has a workflow of its own: no step names a path under
`.github/workflows`, none holds a `cron:` line, and the workflows folder is left as it was found. Adding a workflow with a
timer to the init steps fails it. The stale-names test also refuses `--hosted` and "hosted grading" in the owner's documents.
