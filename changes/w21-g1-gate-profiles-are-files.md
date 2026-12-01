A test tool's gate is a file. The four profiles that were in the code (python-unittest, python-pytest, ts-vitest,
ts-jest) are now files of `profiles/`, with new ones for sbt (ScalaTest and specs2), Maven (surefire), Gradle and a
shell test. A project's pack may hold profiles of its own on main; the same name in a pack wins key by key. Each profile
names fixtures: what its tool really printed for a test that passed, one that failed by running, one that could not
start and a command that named no test, held by `check_profile`. The vitest and jest profiles read only a failing run as
"ran", so a build whose test passed was refused with "showed no test result"; they now read a passing run too.
The test command may use `{class}`, the class a JVM test file makes.
