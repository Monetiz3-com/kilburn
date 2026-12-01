The JVM rules are cut where the core's rule draws the line: reading a test or a stub (its names as a compiler reads them, its
imports, its package, its lines) stays in `readers/jvmtests.py`, text in and facts out; what refuses a spec or a build
(the comparison that says a test loads the code it judges, the language check, the stub check) is in the core's
`gateprofile.py`. A test that loads a class the build writes is now told which class it was and that the spec lists the
file of that class under `stubs` in `task.json` to write the test against it.
