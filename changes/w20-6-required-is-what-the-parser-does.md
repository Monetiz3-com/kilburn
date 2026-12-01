The test that holds the commands page to the real command line decided "required" from Python's own flag, which
differs between Python versions for the argument that takes the rest of the line (`map`), so it failed on 3.9 only.
It now runs the real parser with and without each option and argument and calls it required when the parser refuses,
so the answer is the same on every supported Python.
