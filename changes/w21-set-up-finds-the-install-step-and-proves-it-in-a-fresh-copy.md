Set-up now finds the command that installs a project's packages before its tests can start, from what the repository
holds (a package lock file names npm, pnpm or yarn; requirement files name pip; a poetry, uv or pipenv lock names its
own), writes it as the install step, says it in the list of what it found, and asks the owner nothing. The gate's
proof runs it in a copy with none of the packages installed here, so the proof shows the tests start and pass as a
grade will find them. Where the files show packages but no way to install them, or a JVM build tool fetches by itself,
set-up says so in the list for whoever administers GitHub. The reader lives beside the gate finder in set-up.
