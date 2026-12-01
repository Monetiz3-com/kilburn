A project with several build tools can now pass set-up: the one command kept for code that still reads a single test
command puts each gate's set-up and test command in a shell of its own, so every `cd` starts from the project root
(the second `cd` used to fail and set-up called a healthy project failing). A `gates` entry or a `gate_env` name on main
that cannot be used (no command, a bad name or key, a name that looks like a secret) is now refused by the merge job's
one rule check, in plain words, instead of crashing every pass or being silently dropped, and nothing is graded on
it. A gate's own `servers` are started before that gate and stopped after it, and no other gate's.
