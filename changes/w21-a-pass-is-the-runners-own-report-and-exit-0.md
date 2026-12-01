### Changed
- A pass is the runner's own report of success and exit 0 together, for every shipped profile. Each profile carries
  `acceptance_passed_patterns` and `acceptance_failed_patterns` (the lines its real tool prints when every test passed
  and when any failed, read from the recorded outputs in `profiles/fixtures`): a report that says failed is a failure
  whatever the exit code says (an exit code rewritten to 0 after a failing run no longer reads as a pass), a pass needs
  the pass line and none of the failure lines, and a run with neither shows tests did not run (`mergejob.verdict`, one
  function, read by the spec stage, the build stage). `sh` prints no report, so its profile has none and its exit code is
  all there is.
- What a runner loads by itself to decide how it runs is data of its profile, for every shipped language: `runner_files`
  (globs a build may not add or change: `pytest.ini`, `sitecustomize.py`, `jest.config.*`, `vitest.config.*`,
  `babel.config.*`, sbt's `project/**`, Maven's `.mvn/**`, Gradle's init scripts and `buildSrc/**`, the shell profile
  files) and `runner_lines` (for a file shared with the build, the lines that set the runner in a `package.json`,
  `pyproject.toml`, `build.sbt`, `pom.xml` or `build.gradle`: a change to those lines is refused, a change to the
  dependencies in the same file lands). Every profile counts, whichever language the build is in, and a pack's profile
  may carry the same keys. This closes the class the pytest plant opened.
