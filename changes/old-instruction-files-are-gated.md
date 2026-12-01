### Added
- Where main lists old agent-instruction files (`agent_surfaces`) and `surface_choice` is empty, no agent starts, and
  the tick says why. Each of the three choices lifts it.
- The merge job refuses a change by an agent to one of those files (the usual names, at any depth, and the project's
  own `agent_surfaces`); the owner's own change is not an agent's task and does not pass through it. Both rows are read
  from main, and the settings page says so.
