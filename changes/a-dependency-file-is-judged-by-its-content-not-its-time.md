A file of a dependency folder (`node_modules/.bin`, `.venv/bin`, `venv/bin`) runs only with the content it had when the
run began: the launcher records the names and content hashes of those folders' files, and the guard compares, so a file
dropped there or overwritten, with its time set back, is refused. `find -exec` with a path the run wrote is refused like
any other run of a written file. The check of a plan's names says what it leaves out (a name without capitals, a name
whose lower-case form stands elsewhere in the text), and the yes line says how many names and links it covers.
