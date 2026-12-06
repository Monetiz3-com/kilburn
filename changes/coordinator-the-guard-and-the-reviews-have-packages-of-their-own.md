# The guard's code judges and a review's blocker lines have packages of their own

`scripts/agentguard/` is the package for what the guard judges of code an agent writes and runs, with a ceiling
decided at 600 lines, and `scripts/reviewing/` is the package for a review's blocker lines, with a ceiling decided at
400 lines. Each starts empty; the core keeps every decision.
