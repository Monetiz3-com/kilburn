In a compiled language a test that names a class which is not there does not compile, and "did not compile" is "did not
run". A spec may now land the smallest stub of that class: a file under its task's paths, listed under `stubs` in
`task.json`, holding signatures and one statement that throws and nothing else (the gate profile's `stub` says what a
signature is). A test may name exactly the classes the spec lists; naming any other class the build writes is still
refused. The build must replace each stub. A spec writer of a compiled language is told this, and every spec writer is
told the test names and the command of the gate that guards its code (`gates`), not the Python defaults.
