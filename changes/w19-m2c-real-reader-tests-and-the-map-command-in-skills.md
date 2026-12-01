The plan check and the agents' prompts are now also tested against the real code reader on a real git repository, not
only a stand-in: a plan with good paths passes and one with a misspelt folder is refused with the closest folder, with
the map on, and on an adopted project with the map left to `auto`; a new project is left alone; a builder's prompt holds
the real files, symbols and tests. The planning skills now tell the planner to take file paths from `factory map show`,
and a new file to be listed in `creates`.
