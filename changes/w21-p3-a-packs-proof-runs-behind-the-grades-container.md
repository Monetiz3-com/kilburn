A pack's server is now started, checked and stopped behind the same container wrapper a task's tests run in, not as the
user that holds the merge token; in real work with no wrapper nothing of a change is run at all. The threat model says
which servers run where: a server from main, approved by the owner, runs as the checks do, and the proof of a server a
pack change adds runs behind the grade's container before the owner is asked.
