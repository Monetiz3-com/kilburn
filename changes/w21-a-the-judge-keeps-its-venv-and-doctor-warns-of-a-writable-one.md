# The judge keeps its venv, and doctor warns when the judge's interpreter is writable

The isolated judge uses the `python3` it finds on the allowlisted path as found, so a virtual environment's python
stays that environment's (its packages are what the project's tests need) and is no longer turned into the system
interpreter by following the link; one that reads the tree is still refused. `factory doctor` prints a warning when
the account the checks run as can write that interpreter's folder or its site-packages, with the two remedies: run the
checks in a container, or as an account that cannot write them. The threat model says what the judge does not close
(the gate runs the change's code first, with that account's permissions).
