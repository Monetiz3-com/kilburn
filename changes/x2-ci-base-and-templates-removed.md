# `ci_base.py` and the last workflow template are removed (X2, wave 15)

Only the removed lander paths used them. Removed: `scripts/sfk/ci_base.py` (a project's CI checked its own base with
it, vendored by `factory init`), `templates/ci-base-steps.yml`, the fragments workflow template
(`templates/workflows/factory-fragments.yml`, so the folder is gone), their tests (`tests/test_ci_base.py` and the
template checks of the fragments and the A3 tests) and the line of `init` that vendored `.factory/ci_base.py`. What an
owner loses: a CI step that merged the target branch into the pull request before testing it, and a ready-made
workflow that ran the change-note check from main's copy of the kit. The change-note check itself, `factory fragments
check`, stays.

Also, in this change (the S-F5 fault the coordinator found): the grade of an acceptance test no longer asks the
merge job's own Python what is installed (`find_spec`). A name is not the task's code when it is the standard library's
(by name), a dependency the project declares in its requirements files or `pyproject.toml`, or a file or folder of
the project under `tests/acceptance/`; anything else the task's paths could create is the task's code. The verdict is
the same with or without a top-level `tests` package importable (`tests/test_attacks_sf5.py`).
