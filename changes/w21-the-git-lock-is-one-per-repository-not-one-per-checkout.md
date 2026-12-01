The lock that makes the factory's git steps take turns across the processes of one computer now lives in the
repository's shared git folder, so a project and every linked worktree of it (the kit's own passes make them, and an
owner may run the kit from one) take the same lock; before, a linked worktree skipped it. A test runs pruners in a
linked worktree while another process adds worktrees in the project.
Tests hold it without a race: one process holds the lock while a registry command of another is started, and the
command is shown to wait and then go on when the first lets go, for a project and for a linked worktree of it; with
the lock made a no-op the same step does not wait.
