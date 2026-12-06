### Fixed
- `python3 -m pdb -c continue FILE` and the value options of `cProfile`, `profile` and `trace` (`-o out.prof`,
  `--coverdir cov`) are no longer taken for the file the module runs, so a committed file run under pdb with a command
  is allowed again and a task's own file behind such an option is still refused. The settings page says that the
  `inline` kind also refuses `python -m timeit` and `python -m code`. Each package ending and each `uv run` value
  option the guard reads is now held by a test of its own.
