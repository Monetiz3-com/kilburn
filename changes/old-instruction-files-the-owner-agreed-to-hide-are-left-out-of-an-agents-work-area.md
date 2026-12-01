When the owner has agreed to hide the old instruction files of a project, an agent's work tree (and a reviewer's) is made
without them, file by file (a sparse checkout of that work tree, never a whole folder, and never the kit's own folder):
nothing shows as deleted, a commit made there still holds them, and the project's own checks run in the full copy. The
guard refuses the git commands that bring them back (`sparse-checkout`, `read-tree`, `update-index`, `worktree add`, a
setting of `core.sparseCheckout`, `checkout` or `restore` of a hidden file, `show` or `cat-file` of one at any revision).
A hidden file that is present in a work area stops the next start and is named; `agents.hidden_holds` says what is in
force, for the health check. Other ways to read a file out of git's history (`archive`, `diff`, `log -p`, `grep` of a
revision) are made harder by the work area's absence of the file, not closed, and hiding is advice to a tool that loads
instruction files by their place.
