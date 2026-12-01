The agent's environment dropped CODEX_HOME, so a Codex agent looked in ~/.codex for skills and sign-in while `factory install`
had put the skills under $CODEX_HOME. The variable each model tool uses to move its own folder (install_targets'
home_env) now passes to the agent, and nothing else does.
