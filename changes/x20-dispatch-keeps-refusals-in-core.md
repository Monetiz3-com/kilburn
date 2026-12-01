The command-dispatch move keeps every refusal and verdict in the core: the page-answers refusal for a release card sits in `main()`, and the scan's exit code is `leaks.verdict`, so `commandline/dispatch.py` only carries out what the core has already decided.

`health --post` without a repository in the settings is refused in the core as well, since it reads the project's settings; refusals about how the command was typed stay in the command line.
