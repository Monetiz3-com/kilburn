The Gradle profile's three commands (the acceptance test, the whole run and the canary) now carry `--rerun-tasks`. A second
run of the same test used to print `> Task :test UP-TO-DATE` (or `FROM-CACHE` with the build cache on, even after
`cleanTest`, which was measured on Gradle 8.14.3) and run no test, so the grade refused an honest build. Both outputs are
kept as recorded fixtures and read as "did not run"; the skill of the JVM pack says to run Gradle the same way.

A change that adds `junit-platform.properties` or a file under `META-INF/services/` named `org.junit.*` (the way a JUnit
extension is found by itself) is refused early by the Maven and Gradle profiles, among the files a runner loads by itself.

TestNG finds its listeners the same way, so `META-INF/services/org.testng.*` is on the same list in both profiles. The
command the kit guesses for a Gradle project's own tests (`gradle test`, or `./gradlew test` with a wrapper), in the gate
guess and in what set-up offers, carries `--rerun-tasks` too.

Maven's refusal is proved by profile data only: this machine's Maven cache has no JUnit jars, so the real-tool file
(`tests/test_w21_real_runners_jvm_js.py`) skips its Maven case here; its Gradle case ran and passes.

The command guessed for a JVM project's own tests is now one table, read by the gate's guess and by what set-up offers, so
the two cannot differ. Where the gate's guess found a build or a launcher by its own narrower rules, it now finds what
set-up finds: a project with only `project/build.properties` is sbt, one with only `settings.gradle` is Gradle, a launcher
kept in `bin/` is used, and a wrapper counts only when it is an executable file (a `mvnw` or `sbtw` is used as `gradlew`
was).
