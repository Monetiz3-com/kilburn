`python3 tests/record_profile_outputs.py sbt` now records every sbt fixture the profile reads: the pass, failure, compile
error and no-tests runs, specs2's pass and failure, a root build of two modules with the test failing and with it
passing, and the five canary runs. A graded run keeps the environment the grade gives a runner, plus the machine's
network settings, and fetches sbt's packages one download at a time. The profile gains a `passed-multimodule` fixture,
written from the documentation until it is recorded, and a test that the other module's no-tests line beside a pass
reads as passed.
