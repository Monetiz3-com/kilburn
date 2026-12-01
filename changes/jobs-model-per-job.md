### Added
- `jobs` in the config: for the spec writer, the checkers, the plain builder, the risky builder, the planner and the
  reviewer, which side runs it and which model (empty: the tool's own). A risky task is built by the risky builder.
  Each tool is started with the model its job names: Claude Code with `--model`, Codex with `-m` after `exec`, another
  command runtime with its own `model_flag`. Changing the table changes the command with no code change; the other
  family, at the end of the ladder, runs its own tool's default. A job that names an unknown side is a config problem,
  and `factory doctor` shows one line per job and reports a job whose model tool is not installed.
- With no `production_cmd` set, promotion is refused, no promote item is offered, and the page says "production is not
  set up yet".
- One function, `side_of(cfg, role)`, says which side a role runs on, and the launch, the other family at the end of
  the ladder, the runner's side-wide wait, the fleet and the relay all call it, so a job moved to the other side is on
  that side everywhere. The risky builder is chosen from the task's manifest on main only.
