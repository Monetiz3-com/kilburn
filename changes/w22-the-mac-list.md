### Fixed
- Tests that held only on Linux now hold on a Mac too: a file name that is not text goes into git's tree and never on
  the disk; a gate's environment is read name by name (a Mac's `printenv` takes one); the memory folder is tested in a
  folder that exists; a JDK is "there" only when `java` and `javac` run (a Mac has stubs that say none is installed);
  the judge's pytest is asked of the interpreter the judge finds, run with `-I`, and the cases that need it skip in
  words where that interpreter has none (a pytest in a user's own site is not read, on purpose).
- The entry script an agent's container starts makes its log folder with `mktemp -d "${TMPDIR:-/tmp}/sfk-servers.XXXXXX"`:
  a Mac's bare `mktemp -d` makes it under the user's own temporary folder and reads TMPDIR not at all.
- The walk that removes a piece of the kit names the piece and what the walk had said when it does not end in 600 seconds,
  and the cases that land a change through the owner's approval copy say what the machine said when nothing landed.
- The owner's `approval_sync` command runs on every pass and must be safe to run again: the records are read-only files,
  so a plain `cp` over one that is already there fails for every account but root, and nothing landed from the second
  pass on, with only "approval_sync failed". The settings page now says so and gives one example that copies only the
  records not there yet (run twice, and three times, as a user that is not root, in a test), and the pass says in words
  that permission was denied, most likely because the copy command tried to overwrite a record already in the store,
  and keeps the command's own words after it.
- `factory doctor` says which `python3` the judge will run and, when it cannot import the runner its command names (a
  pytest installed in a user's own site is not read, on purpose), what to do: a virtual environment made with `sudo`
  that only an administrator can write, first on the PATH of the process that runs the factory.
- `tests/fast.py --non-root` runs the fast set as a user that is not root, in a copy of the checkout that user owns (a
  clone for the history, the working tree laid over it, no git setting of the caller); `tests/full.py` runs it after the
  linked-temporary-folder run. Every machine here is root and CI is the only place the tests ran as a user: a copy
  command that only worked for root (a factory that lands nothing from its second pass) was invisible. Where the run is
  already not root it says so and runs as it is. `tests/test_publish_check.py` no longer lets the caller's git settings
  reach the commits it makes.
- A folder on the PATH that the user cannot search no longer makes the command runner raise: it says "command not found
  (Permission denied)" with exit code 127, as for any missing program.
- The children test's note said a command could be left unlisted by an exception raised between its birth and its listing; the case that holds it waits until the command is listed, and a case with a slow birth holds the window.
- The words about `approval_sync` say "most likely a record already in the store" only when the command's own words name
  a file that is in the store; any other "Permission denied" (a cloud folder that refuses a key) keeps only the command's
  words. A program given by path that exists but cannot run says "cannot be run (Permission denied)" with exit code 126,
  as a shell does; a bare name on a path folder that cannot be searched stays 127. The test run as another user says in
  words when that user cannot reach the kit, and never fails for where the kit is installed.
