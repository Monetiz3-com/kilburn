# The monitor and the replay of a review leave the core

The monitor's table of what agents and outsiders write (`monitor.py`) and the replay of a whole run through the
current checks (`review.py`) move from `scripts/sfk/` into `scripts/monitoring/`, unchanged. Both only report: a
flag goes to the records and to the owner, and nothing here blocks, parks or lands. The hook, the classifier and every
refusal stay in the core.
