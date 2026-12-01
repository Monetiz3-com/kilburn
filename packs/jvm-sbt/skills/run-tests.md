---
name: jvm-sbt-run-tests
description: Run the tests of an sbt project and read the result. Use when you build or check a change in a project with a build.sbt.
---

# Run the tests of an sbt project

## When

You are building or checking a change in a project that has a `build.sbt`, and you need to know whether its tests pass.

## Do

1. Run `sbt -batch test` from the project folder. `-batch` stops sbt from waiting for input, which would hang the run.
2. To run one test class while you work, run `sbt -batch "testOnly com.example.MySpec"`; run the whole `test` before you finish.
3. Read the end of the output. A pass ends with `[success]` and a line like `Tests: succeeded 12, failed 0`. A failure shows `[error] Failed tests:` followed by the class names.
4. A compile problem shows as `[error]` lines with a file and line number before any test runs: that is a build failure, not a test failure; fix it first.
5. In a multi-project build, run `sbt -batch "projectName/test"` for the part you changed, then `sbt -batch test` for all of it.

## Never

- Open the interactive `sbt` shell or use `~test`: they wait for input and never end.
- Treat a line of `[warn]` as a failure, or a run with no `Tests:` line as a pass: no test ran.
- Change a test to make it pass.

## Done when

- `sbt -batch test` ends with `[success]` and names the number of tests it ran, with none failed.
