A git command that changes the repository's own records and has waited ten minutes for another process's lock is no
longer run without it: it is not run, and its result says so in words (it was sixty seconds, and then the command ran
without the lock, which is the fault the lock stops). The lock is released by the system when its holder ends or dies,
so a wait is only ever on a process that is alive. The test that tried to reproduce the race without the lock is
removed, because it depended on timing; the proof that a command waits for the lock and goes on when it is let go
does not.
