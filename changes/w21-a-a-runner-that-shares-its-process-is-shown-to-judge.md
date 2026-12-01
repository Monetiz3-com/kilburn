# A runner that shares its process with the code is shown to judge

For the tools that run the code they judge in one process (jest, vitest, Maven, Gradle, sbt), the grade writes a failing
test of its own into the acceptance test's folder under a name made at that moment, runs it with the acceptance test in
one run of the tool, and removes it. It believes the run only when the tool's own report names that test failed and
the acceptance test passed, whatever the exit status says. An extension that swallows failures makes the kit's test
pass as well, and the grade says the runner did not judge. The judge's files for the Python profiles are now taken
from the root's own git folder before any command of the project runs, as tars beside the tree, so a replace ref or a
rewritten `.git` that a command of the change leaves cannot change what the judge unpacks; a star import in a
Python acceptance test is refused, because a package's `__all__` names modules nothing here follows.
