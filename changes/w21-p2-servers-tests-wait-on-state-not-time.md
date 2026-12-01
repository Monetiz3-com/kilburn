The servers' tests wait on what happened, not on a time

The tests that a server is gone after its block, after a failed start or after an interrupt now wait until the process
has ended (up to a minute, and say so in words when it has not) instead of sleeping a fifth of a second; the ceilings on
how long a limit takes are a minute, and the check that the container's entry script leaves nothing behind looks only at
the log names it could make.
