# The kit's own merge train is removed (X2, wave 15)

A project being adopted lands by its own queue, which lives in its own repository, and by the coordinator's ruling the
factory hands nothing to it. Removed: `scripts/sfk/train.py`, the `train` command, `init --train`, `--ci-workflow` and
`--train-timer-costs-money`, the train workflow template, its vendoring and timer in set-up, and `timer_cost` which
only it used; `lander_kind` no longer accepts `train`. What an owner loses: a merge queue that lands ready pull
requests together on one CI run. The machine pass lands one change at a time. Tests of the train are removed with it.
The lander tests that named `train` as the other lander now name `hosted`.
