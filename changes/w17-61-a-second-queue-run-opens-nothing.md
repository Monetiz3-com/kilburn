# `factory queue` run twice at once opens one card, not two

`queue.run` listed the cards and then created the missing ones with no lock, and the merge job calls it too, so two runs
in the same moment each opened the same cards. `queue.run` now takes `.factory/queue.lock` and, when another run holds
it, opens nothing and says so in a line. The lock itself had a gap the second run reached at once: the file was made empty
and then written, so a second look in between read "no process" and took it over; `runner.Lock` now writes the stamp to
a file of its own and links it to the lock's name, so the lock is never seen empty. `tests/test_queue.py` runs two
threads with a slow `create_issue` (the time between the listing and the new card); before, four cards were opened,
now two. Taking the lock out of `queue.run` fails it. Lines before → after: 20,879 → 20,900 (the lock is the cost).

Round 2: a stale lock (left by a crashed run) was taken over by reading its text and unlinking it, so two runs at the same
moment both took it and opened every card twice. `runner.Lock` now holds the kernel's own lock on the file
(`fcntl.flock`, non-blocking): it is let go when the process dies, so nothing is ever stale and nothing is taken over; the
file holds the pid only for whoever is refused. `lock_stamp` and `lock_held` are gone (about 25 lines fewer).
`tests/test_queue.py` runs the two-thread case again with a dead pid's text in the file. Taking the `flock` out fails both.
