`factory map ask "<question>"` is a command of the map: a model chooses at most a few search words, the map's own `find`
runs for them, one more round at most, and the answer says it is approximate. The project's settings now reach the map's
command line (the core's one call passes them), and the model is run only through the runner's own launch (behind its
relay, in the sandbox the settings name), never directly. The gate that adds the analysis to an agent's prompt moved from
the core into the slice of the map (`prompting.mapslice`), which is where that text is made; the core imports the analysis
only in the runner's one call for the refresh, and a test names that one call.
