# The queue's memory of the cards it just opened covers every process of the computer

The queue counted the cards it opened in the last ten minutes in memory, so `factory queue` typed by hand and the machine's
queue pass a few seconds apart could still open a task twice behind a listing from GitHub that is behind. The memory is now
a small file in the project's git folder (never tracked, shared by every process of the computer), written and read only by
the run that holds `queue.lock` (the lock that already keeps two runs from opening at once), and a card is counted from it
only while a read of the card itself finds it. A test runs two real processes against one GitHub whose listing is always
behind: after the first, the second opens nothing again; started together, each task is opened once. This closes what the
note "the queue's memory of its own cards is per process" left open.
