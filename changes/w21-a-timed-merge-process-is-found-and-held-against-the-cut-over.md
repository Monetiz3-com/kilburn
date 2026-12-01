A project's own merge process that runs on a timer (a scheduled workflow that merges or pushes, reading a label or not) is
now found by set-up, said in plain words ("your project has its own merge process on a timer"), and put on the list for
whoever administers GitHub; the cut-over's first two steps (the old queue is frozen, its last run has finished) are not
done until that workflow is no longer on main. The reader of timers moved to readers/workflows.py, beside what doctor
reads.

A project's formatter is given only the kinds of file it is for (a Python formatter never sees JSON or Markdown), a JSON
file that no longer reads after any formatter is put back as the kit wrote it with one plain line, and set-up ends only
after reading its settings back the way doctor does.
