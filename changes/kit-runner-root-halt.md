### Fixed
- A halt now stops every agent when the runner's root is a linked git worktree of the project. Agents took git's
  common dir as their root, which names the main checkout, so they read the halt marker, wrote records and guarded
  `.factory/` there, while the runner and `factory halt` used the runner's own root: a halt stopped no running
  agent, and an agent's security halt never reached the runner. An agent's root is now the folder holding its
  `.factory/work/` worktree, else its checkout's top level. Found by the first end-to-end run on a real project.
- The pre-tool hook now fails closed on a broken halt context. An unset, empty or relative `FACTORY_HALT_FILE`, a
  dangling or other link, a folder at the marker, or a path that cannot be checked used to read as "running" and
  allowed the call; each now ends the turn. Only a missing marker at a valid absolute path means the team runs.
- The halt marker is now bound to the runner's root: the hook refuses a call unless `FACTORY_ROOT` is absolute, its
  `.factory` is a real folder, and `FACTORY_HALT_FILE` is exactly that folder's `halt`. A marker path under a missing
  folder, outside the root, or with another name no longer reads as "running".
- An agent's root is found from its working folder as given before the resolved one, so a `.factory/work` that is a
  link to another disk still names the runner's root, and a role started in a runner root below its checkout's top
  level keeps that root. Before, either case made the agent's own checkout its root and a halt read as "running".
