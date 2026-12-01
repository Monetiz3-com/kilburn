### Fixed
- The look on a project of tens of thousands of files takes about a seventh of the time (11 seconds to 1.4 on 30,000
  files): a path that carries none of an entry's name is no longer asked of the generated-folders list, only the paths
  that carry a name are asked of the names, and the same tree is not read twice. A line is said on the terminal before
  the slow steps.
- With no settings, with settings the yes would refuse, or with set-up's settings waiting for their merge, the look's
  last line says to run the look again after the step, and prints no `--plan` that set-up would make stale.
- `factory precheck` is let through for a project whose settings hold keys this version lacks (it reads the computer
  and the folder, not the settings).
