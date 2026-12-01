A gate's own profile now judges the tests that belong to it. The merge job read the project's one `gate_profile` for
what says a test ran or did not run (and did not compile) and for the command that runs one test, so on a project with
a Scala gate and a web gate the profile was the wrong one for one of them. Each judgment of a new acceptance test, and of
the judging command of its spec, now takes the profile of the gate the test belongs to; the project's `gate_profile` is
only the default for a gate that names none. A gate naming a profile that does not exist is refused by name at the
rule check.
