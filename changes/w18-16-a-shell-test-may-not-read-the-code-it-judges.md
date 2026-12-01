The rule that an acceptance test may not read the code it judges covered only Python and TypeScript or JavaScript, so a
shell test that grepped the source landed (the manifest's accept is itself a shell command). Every other test file is
now judged by what its commands name: code under the task's paths may be run (as the command, or the script of an
interpreter) or asked for with test -f, and no command may read it.

The hello example's acceptance test now runs src/greet.py instead of importing it, the form the rule allows.
