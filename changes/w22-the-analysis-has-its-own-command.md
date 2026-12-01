The analysis has its command in its own package. `factory analysis status` counts what the analysis holds against the
map's areas with no model run, and `factory map ask "<question>"` has a model choose search words and runs the map's own
search for them (at most two model runs; hits from the analysis come after the hits from the code, each with its label).
The command line asks the analysis package first, so `map ask` is its own and every other `map` command is the map's.
The model is run only through the runner's own launch, in an empty folder of its own.
