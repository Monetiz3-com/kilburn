# A merge whose reply was lost is landed, not refused

GitHub can make a merge and lose the reply. The merge job then said "merge refused by GitHub", skipped the check that
what reached main is what it graded, and never looked at the change again, because the pull request was no longer open.
After a merge that raised, the job now asks GitHub whether the change landed at that head; if so it carries on exactly as
after a merge whose reply came (the tree check, the owner's decision marked, the parent task's accept), for a task change
and for a settings change. A merge that did not happen is still refused with its reason. Tests drive the machine pass with
the tests' in-memory GitHub made to lose the reply (`fail(..., after=True)`).
