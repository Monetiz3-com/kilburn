A gate may name its own `launcher` (the project's wrapper script, instead of the bare `sbt`, `mvn` or `gradle`) and its
`module` (a sub-project): the gate profile's command puts them where the tool wants them (`core/testOnly ...` for sbt,
`-pl core` for Maven, `:core:test` for Gradle). The shipped sbt, Maven and Gradle profiles say in their own text what they
assume (a build file at the root of the gate's folder, the bare tool on the path, JUnit for surefire), and `doctor` says in
plain words when the files show the assumption does not hold: no build file where the profile expects one, or a wrapper
script the profile's bare launcher would pass over.
