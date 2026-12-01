What set-up offers as the project's checks that must stay green is now only what is one plain check: a line of a CI
file, a package script's body or a make target's recipe that is a single command starting with a known check tool
(after a runner such as `npx`, `python -m`, `poetry run` or `uv run`), with no second command, pipe, redirection,
comment or substitution. A package script or make target is offered by its name only when its own body passes the same
rule, and the question says how many lines were found and not offered, and how many honest ones lie beyond the first
eight, so no default holds a command that does more. The owner can still type any command. The services a job names
stop at the job's own indentation, so its `steps` are no longer called a service. Each question about who set the checks
up, the services and the database says where its answer goes (the closing steps only), and Docker missing is a note that
set-up goes on with. The time allowed takes digits 0 to 9 only, from 1 to 1440 minutes, and says so otherwise.
