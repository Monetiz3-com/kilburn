### Added
- `factory install --tool NAME [--force]`: copies the flow skills into the folder the model tool reads
  (`<skills folder>/<skill name>/SKILL.md`, last line naming the kit version) and writes a map of at most one hundred
  lines between markers in the tool's instruction file. Where each tool keeps these is a table in `adapters.py` that
  `install_targets` in config can override. Installing twice changes nothing; a skill edited by hand, or a file the kit
  did not write, is reported and kept unless `--force` is given; text outside the markers is never changed and no
  file is ever deleted. `factory doctor` reports, for each tool that has been installed, every missing or out of date
  skill by name. The second tool's default folder is its user-level one (`$CODEX_HOME/skills`, or `~/.codex/skills`); a project-level
  folder is an override. A skill without a `name` and a `description` is refused, and `--force` replaces only a skill
  the kit wrote. `docs/INSTALL.md` says what was confirmed, on what date, and what was not.
