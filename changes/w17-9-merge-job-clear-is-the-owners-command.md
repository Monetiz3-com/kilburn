# `merge-job --clear` is an owner's command: an agent cannot lift the merge halt

With the agent mark set, `resume` was refused but `merge-job --clear` exited 0, deleted the halt file, and the hook
allowed the command: a builder could restart landings after the tree-mismatch stop. `merge-job` is now in the one list of
the owner's commands (`hook.OWNER_ONLY`), which the hook and the agent mark both read; `merge-job` has no other use since
the loop went, so the whole command is the owner's. `tests/test_attacks_practice_guard.py` drives it through the command line
with the mark set (refused, the halt file stays) and through the hook (blocked); taking `merge-job` out of the list fails
it. The two setup skills name it among the commands an agent hands to the owner.
