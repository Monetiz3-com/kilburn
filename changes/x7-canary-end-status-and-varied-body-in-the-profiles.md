Each canary profile (jest, vitest, Maven, Gradle, sbt) now carries `exit`, the status the runner ends with when one test
fails and one passes (1; measured on the real Maven, Gradle, jest and vitest through the end-to-end file, taken from the
documentation for sbt), and a canary body that asserts `{a}` against `{b}` instead of one fixed line. The isolation text
says what stands against a product that forges the report from inside the run: main's acceptance test drives the
product from outside, the other family's review, and the owner.
