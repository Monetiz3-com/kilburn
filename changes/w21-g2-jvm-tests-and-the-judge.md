The rule that an acceptance test may not load the code it judges now holds for Java, Kotlin and Scala, by the import
form the gate profile names (`imports`, `package`): an import of the class, of a package that holds it or of a selector
naming it, its dotted name, a path to its source, and its class used in its own package are refused with the line. A
test file no profile reads is refused ("the factory has no test runner for .xyz files; add one in the project's pack")
and is never read as a shell script. The judge must be shown a test in the language of the code it judges: a script in
another language that only starts the build tool is not a test. The check that the judging command runs every added test
is made for every language, from the profile's `passing_test`; where a profile has none for a kind of file the spec is
refused and the check is never skipped.
