A git fetch, pull, gc, repack, prune or fsck (and any git command given `--all`) now takes the same lock across
processes as `worktree add`, `remove` and `prune`: they check that every object is there and read the HEAD of every
worktree of the repository, so a fetch could stop with "bad object worktrees/<name>/HEAD" when another process was half
way through making one (seen in the plan check run by several processes at once). A plain read of one ref, a status
or a log still never waits. Two tests make a worktree record by hand that a fetch trips on, hold the lock, and show
the fetch waiting and then succeeding; with the lock made a no-op the same fetch fails on the bad object.
