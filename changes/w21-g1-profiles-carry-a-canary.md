Every gate profile whose tests share a process with the code they judge (jest, vitest, Maven, Gradle, sbt) now carries the
data of a canary: the text of the smallest test that fails by an assertion, the one command that runs the acceptance test
and the canary together, how the tool's own report names a test and the patterns for "this test passed" and "this test
failed". Each is held by five recorded runs of the real tool (the honest one, all passed, no canary, no acceptance test,
nothing; sbt's written from its documentation and said so): `factory pack check` and the fixture tests read every run as
what it is, and only the run in which the canary failed and the acceptance test passed is judged.
