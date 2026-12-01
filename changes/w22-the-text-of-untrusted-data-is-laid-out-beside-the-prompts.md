The text an agent is given as untrusted data (the pull request's retry data and the merge job's notes, each as JSON
inside a fence that no string in it can close) is now laid out in `scripts/prompting/layout.py`, beside the rest of what
an agent is told, character for character as it was. The fence itself stays in the core. The core is 31 lines shorter.
