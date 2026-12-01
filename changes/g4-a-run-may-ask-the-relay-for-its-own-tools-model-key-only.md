The relay signs a model call only for a provider the run's tool uses. The runner says which when it opens the run's
socket (the settings' `providers` for the side, else the tool's own: `anthropic` for Claude Code, `openai` for Codex; for
a tool that names none, every provider that no other configured tool uses), and a request for any other provider is
refused with "this run's role does not use that model" and noted in the run's call log without the key or the body. The
agent's environment names only its run's providers. Before, the provider was the agent's to name, so an agent in a box
could ask for another role's model key to be used.
