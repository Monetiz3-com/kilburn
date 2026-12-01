The factory's git steps already took turns across the threads of one process. They now also take turns across the
processes of one computer (the runner, the machine, a person's command) by a lock kept in the project's git folder, so
one process's `git worktree prune` can no longer land inside another's `git worktree add` and break it. A test runs two
processes that prune while a third adds worktrees, and a slow test shows that without the lock the same run breaks an
add.
