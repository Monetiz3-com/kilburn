### Fixed
- The names found to hold a deploy verb are passed to an agent's guard in a file of the run's folder named by
  `FACTORY_DEPLOY_NAMES_FILE`, as the hidden list is, and no longer in one environment string: on Linux one string of
  the environment may not be longer than 131,072 bytes, so a project with about a thousand such names could start no
  agent ("Argument list too long"). The file is mounted read only in a box and is not for agents to read.
