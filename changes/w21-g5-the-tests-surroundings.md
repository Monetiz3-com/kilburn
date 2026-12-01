A gate's commands can now pass through a named list of the machine's settings (`gate_env`: `JAVA_HOME`, `SBT_OPTS`,
`MAVEN_OPTS` and the like): names only, read from main, with the value taken from the machine and never from the
change, and a name that looks like a secret is refused when the settings are checked and again when a command runs.
The build tools' caches can be kept between runs in a folder on the machine (`gate_cache_dir`, read from main): each
run starts from a copy in a home folder of its own, thrown away after the run, so a change's build cannot poison the
next run, and only main's own full run, with every gate green, replaces what is kept. The documents say what real
mode's closed network means for fetching packages and the one setting (`sandbox.network_allow`) that opens the
project's own package hosts; a new real-run check (item 38) lists what only a real run can show.
