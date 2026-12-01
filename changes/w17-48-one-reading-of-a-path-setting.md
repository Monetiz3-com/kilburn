# The hook and the merge job read a path setting one way

`hook.glob_re` stripped a leading `./` and `mergejob.glob_re` did not, so the hook refused an acceptance-test edit that
the machine then landed; and the runner joined a task's paths with a comma while the hook split on it, so a path with a
comma was cut in two. There is now one `glob_re` (in `common.py`, which both import), and the paths travel one to a line.
`tests/test_w17_path_reading.py` checks both through the hook's own reading and the merge job's. Removing the `./` step
from the shared function fails the first test. Lines before → after: 20,849 → 20,846.

Round 2: a task path holding a line break passed the manifest check, reached the hook as two paths and the merge job as one; `tasks.path_problem` (the one path rule) now refuses any control character, and `tests/test_w17_path_reading.py` checks a line break, a carriage return, a NUL and a tab. Removing the check fails it.
