The lock that makes the factory's git steps take turns across the processes of one computer now holds only the git
commands that change the repository's own records (`worktree`, `gc`, `prune`, `repack`). Reads, fetches and status
never wait for it, so a long fetch by one pass no longer holds up another's page refresh or tick. A command waits for
the lock at most sixty seconds and then goes on, so a hook that runs kit code inside a git step cannot hold it forever,
and the lock is released when its process dies.
