---
name: jvm-maven-gradle-run-tests
description: Run the tests of a Maven or Gradle project and read the result. Use when you build or check a change in a project with a pom.xml or a Gradle build.
---

# Run the tests of a Maven or Gradle project

## When

You are building or checking a change in a project that has a `pom.xml` (Maven) or a `build.gradle` or `build.gradle.kts` (Gradle).

## Do

1. For Maven run `mvn -B -q test` from the project folder; for Gradle run `./gradlew test --console=plain --rerun-tasks` (use `gradle` only when there is no `gradlew`).
2. To run one test class, run `mvn -B -Dtest=MyTest test` or `./gradlew test --rerun-tasks --tests 'com.example.MyTest'`; run the whole `test` before you finish.
3. Read the end of the output. Maven prints `Tests run: 12, Failures: 0, Errors: 0` and `BUILD SUCCESS`; Gradle prints
   `BUILD SUCCESSFUL`. A failure shows `BUILD FAILURE` or `FAILED` with the test names.
4. The details of a failure are in `target/surefire-reports/` (Maven) or `build/test-results/test/` (Gradle).
5. A compile error stops the build before any test runs: fix it first; it is not a test failure.

## Never

- Use `-DskipTests`, `-x test` or `--offline` to get a pass.
- Treat a build that printed no test count as a pass: no test ran.
- Change a test to make it pass.

## Done when

- The build ends with `BUILD SUCCESS` (Maven) or `BUILD SUCCESSFUL` (Gradle), and the output names the tests it ran with none failed.
