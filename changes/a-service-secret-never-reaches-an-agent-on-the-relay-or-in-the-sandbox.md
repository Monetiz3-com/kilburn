A secret stored for an outside service no longer reaches an agent when the agent runs behind the relay or in a
sandbox, even if its name is listed in `agent_env`. The list of names that never reach an agent now includes the
services' secrets on every path that builds an agent's environment (a direct run, the relay, the container).
