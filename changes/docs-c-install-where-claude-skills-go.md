### Fixed
- `docs/INSTALL.md`: Claude Code's skills go into the project's `.claude/skills/` unless the project already has its
  own instruction file, and only then into the shared `~/.claude/skills`; install commits nothing, and `CLAUDE.md` and
  `AGENTS.md` are the owner's to commit or not.
