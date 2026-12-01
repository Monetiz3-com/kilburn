# Room for the first day's fixes, and an appending word the guard now skips

A first read-only look at two real projects, and a simulated first day on each, found about forty-five faults before
the freeze. Most are in the look, the yes, the new home and set-up's own endings. The fresh start's package may hold
6,200 lines and the chat start's 3,600 for their fixes, so that the core and the set-up package stay inside their numbers.

The guard's rule against a command that leaves a server running skipped a plain word like `A=1` in front of the
command but not an appending one (`A+=1`): three of those in front hid `setsid` from the rule. Both are skipped now.
