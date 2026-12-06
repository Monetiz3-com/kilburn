When `plan check` stops at its time limit on a very large project, it now names the requirements it did not reach (the
first five, then how many more), in the order R-1, R-2, ... R-10, and says to run the same command again: what was
searched is kept for that commit of main (`.factory/work/plan-check-code.json`), so the next run goes on from there and
the notes are the same however many runs it took. When nothing can be kept it says no such thing.
