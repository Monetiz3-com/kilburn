### Added
- `factory map build | show | check | lines`: a computed map of a project's code, built by a new package of its own
  (`scripts/codemap/`, standard library only, its own 2,500-line ceiling held by a test). It reads one commit from
  git's own objects (never the working tree, nothing from the project is run), finds the project's areas by rules
  (build files, workspaces, size caps; none under test, fixture or example folders; grouped by top-level folder
  when there are over 300), counts files and lines, leaves out vendored, generated, minified, binary and oversize
  files and says so (their size is kept, and a task that names one counts it at full size), and keeps the result per
  commit in the factory's ignored folder, shared by every worktree of the project, with a cache keyed by each file's
  content and the Python minor version. A change to one file re-reads one file. The same commit, reader version and
  Python minor version give the same bytes. `map show` is three plain sentences with numbers, then a table.
- `docs/COMMANDS.md` has a section for `map`.
