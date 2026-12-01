A server that does not start is no attempt of the card's

The servers an agent run needs are now started before the attempt is written on the card, so a server that does not
start leaves the card's failure counts where they were, and the card says so once in plain words. In a container, the
entry script's own line (exit 125, `factory: server <name> did not start`) is a named wait, not a failure. A garbled
recipe of a server a run names is said in plain words, and a gate turns it into "not run". The hook now tells a lone
`&` from one inside quotes (`grep '&'`, `awk -F '&'`, a commit message), and also refuses `docker container run -d`,
`--detach=true`, `docker start` and `pg_ctl ... start`, and a start command written with other spacing or a leading `./`.
