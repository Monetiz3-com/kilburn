The text an agent is told (the instructions each role finishes with and the assembly of its prompt) moved out of the
core into `scripts/prompting/`, with a ceiling of its own. It is advice to a model, and the runner reads GitHub
afterwards and never trusts what an agent prints. What decides stays in the core: the role tables, the fence round
untrusted data, where lessons and skills are read from on main, and the refusal to show an agent the hidden checks
folder. `agents.prompt` is the one way in. Nothing an agent is told has changed.
