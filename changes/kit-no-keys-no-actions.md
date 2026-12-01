### Changed
- Agents get no model API key by default: `agent_env` is now empty, so Claude Code and Codex run on their own
  sign-in on the machine. Add a key name to `agent_env` only if you choose to bill an API key.
- The live hook check runs on your own machine with the signed-in `claude`, not in GitHub Actions. The
  `live-hook` workflow and its secret are gone. The check now gives the agent the same environment a real builder
  gets (the allowlist, no key), so a pass also proves the CLI's own sign-in is enough.
