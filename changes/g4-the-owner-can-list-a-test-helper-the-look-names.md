A script that only tests and mentions a release word (a helper that greps for `deploy`) no longer leaves the owner with a
refusal they cannot read. The refusal names the file and the word, and says the owner can list the file in the setting
`deploy_files_ok`. A listed file is not named by what it holds, so `npm test`, `make test` and the script that runs the
helper run; what a listed file runs is still followed, so one that runs a real release script is named, and so is whoever
runs it. A path that is a link, sits behind one, leaves the project or was not read is ignored. Adding a path is a
lowering and is said so. `doctor` lists what the look named and why, one line per name with the word found.

The sentences of the look's limits say their numbers in the unit that reads (bytes, kilobytes, megabytes; a fraction of a
second as it is) and count in the singular and the plural; and a file the look did not read, or one in a nested
repository, is now refused with its own sentence through the guard, in a test that has the file in the work tree.

A change to `deploy_files_ok` (or a shorter `agent_deny`) lands only on the owner's record, like every settings change: a
task branch cannot carry the settings file at all, and the settings branch waits for the owner's approval of that exact
version (shown through the merge job).

Listing a file is not silent: `doctor` prints one `warn` line for each listed file that holds a release word and is let
through ("tests/helper.sh is listed in deploy_files_ok and holds a release command (`deploy`): an agent may run it by
name"), so an owner who lists a real release script by mistake is told what they allowed. A listed file that runs a
named script is still named, and gets no such line.
