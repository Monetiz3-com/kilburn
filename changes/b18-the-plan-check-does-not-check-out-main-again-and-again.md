The plan check the queue and the page run no longer checks out the whole of main when main has not moved since the
last answer (the answer is kept in the runner's own folder, per commit and settings), and a checkout left behind by a
pass that was stopped is swept at the next pass (and git is told to forget it).
