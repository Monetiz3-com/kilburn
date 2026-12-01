The full run is needed with several gates whatever the scope, runs every gate (`run_set` with all gates, which also
writes the build tools' caches back) and names a failing gate; the scoped acceptance run reuses the gates' list of
files that build, pin or configure the project and adds only what it lacks, so there is one notion of what a change
reaches. A test goes through the real code map: a change reaches its own task and the tasks of the code that imports
what it changed, and no others.
