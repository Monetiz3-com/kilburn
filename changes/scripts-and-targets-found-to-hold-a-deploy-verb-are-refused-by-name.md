The guard refuses an agent a command that runs a script, a make target or a package script that the look at the
project's files found to hold a deploy verb (`make deploy`, `npm run deploy`, `./release.sh`, `python deploy.py`,
`sh release.sh`, also behind `sh -c` and `env`), and says which setting holds the list. The names are found at each
launch from the make files, package files, shell scripts and workflow files, and passed to the agent's guard as the
deny list is. A script the look did not find to hold a verb runs; the guard refuses named commands, not deploying.
The verbs are the ones the deploy question's scan already uses; a script or target that holds none runs.
