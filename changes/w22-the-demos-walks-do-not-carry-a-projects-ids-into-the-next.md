The walks of `factory demo` no longer carry one project's requirement ids into the next. The half-built walk gives its
project its own id pattern, which `plan` keeps in a module variable, and the demo runs its three walks in one process: the
JVM walk then read its `R-<n>` requirements with the other project's pattern and traced "0 of 0 requirements" at step 81,
though it passed on its own. Each walk now starts from the kit's own ids and puts them back when it ends.
