The paragraph of the code map that an agent is told (`codemap.section` and the small helpers only it uses) moved out of
the core into `scripts/prompting/`, beside the rest of what an agent is told. It is text for a model and nothing reads
it back. The map's reach and design checks, which return refusals, stay in the core. Nothing an agent is told has
changed.
