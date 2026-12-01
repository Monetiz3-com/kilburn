### Fixed
- The fleet engine (`factory.py fleet`) now starts its builders the same way the runner does. It builds the command
  through the runtime's adapter, so the prompt modes `arg` and `file` work. A runtime that runs the kit's pre-tool
  hook (Claude Code) gets it through `--settings`. Every builder gets the full safety context: worktree, branch,
  halt file, records folder and classifier. Each turn's run folder gets `meta.json` saying whether the hook was on.
  Before, fleet builders ran the bare model command with no hook, so nothing judged their tool calls, and under the
  fail-closed rule they could do nothing.
