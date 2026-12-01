The agent's guard refuses two commands that are the owner's only with a flag, before the command even starts: `factory
fresh uninstall --undo` (it removes a file the kit made) and `factory install --take-over` (it replaces a newer set of
skills). The same commands without the flag stay open to agents. The commands refuse inside an agent's run and without
a terminal on their own as well.
