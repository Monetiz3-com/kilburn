A project can name one quick command (`fast_check_cmd`) that starts it and runs a small part of its tests. The builder
is told to run it first and again before it pushes, and the grade runs it before the full tests, so a build that
breaks it is told so before the gate runs. A project with no such command is graded exactly as before.
