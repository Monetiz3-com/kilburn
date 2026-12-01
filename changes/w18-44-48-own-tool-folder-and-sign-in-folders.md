The agent now gets only the folder variable of its own model tool (CODEX_HOME for a Codex agent), not every tool's. The
guard also stops a cd into, or an archive of, the model tools' sign-in folders (~/.codex, ~/.claude) as it does for
~/.config/gh, and reads a path with ./ or // in it as the plain path.
