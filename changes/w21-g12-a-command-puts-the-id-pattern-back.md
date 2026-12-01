A command that reads a project's own requirement ids (its `id_pattern`) now puts the plan's pattern back when it
returns, or fails: the command line, the merge job's grading and tick, and the runner's pass after it. Before, the
pattern stayed set for whatever ran next in the same process, so a test could read the ids of an earlier project.
