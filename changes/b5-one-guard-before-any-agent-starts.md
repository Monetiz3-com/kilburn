In real work an agent now starts only inside the sandbox, whichever way it is started. Before, only the runner's tick
checked; the step, the agent launcher and the relay's launcher did not. One guard (`sandbox.require`) now runs at the two
places a model tool's process is born, and a test fails if a new place appears that does not call it. Doctor no longer
sends a test request to a model tool in real work, since that would start an agent outside the sandbox.
