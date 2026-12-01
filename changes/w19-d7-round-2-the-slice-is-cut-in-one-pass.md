The part of the code map given to an agent is now cut to its limit in one pass instead of one line at a time: a folder of
fifty thousand files took minutes before and now takes a moment. Documents and data in the task's paths are one count
line, not a row each, since the limit does not count them either. When the map of a pull request's head cannot be built,
the reviewer is no longer told that every public name was removed.
