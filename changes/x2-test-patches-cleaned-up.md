# Three tests that built another test by hand left its patch on for every later test

`test_jobs` and `test_adopt` call `setUp()` of a runner test by hand, so its cleanups never ran and the stand-in for the
agent's worktree stayed in place; in the fast set's shared workers `test_records` then found the records file inside the
"worktree" and failed. Each now runs the built test's cleanups when it ends. Test files only.
