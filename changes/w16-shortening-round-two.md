# Shorter again, same behaviour: single-use helpers folded in, long docstrings cut to what a reader needs

`flow.resort` and `mergejob.open_fix_task` are folded into their one caller; the long docstrings of `mergejob`, `runner`
and `hook` say what a reader needs (the list of environment names in `hook`'s module docstring is now a pointer to
`context()`, which names each one). No test was changed or loosened.
