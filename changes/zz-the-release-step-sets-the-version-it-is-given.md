The release step now sets the version it is given: `python3 scripts/releasing/setversion.py 0.9.2` sets the code,
`pyproject.toml`, `uv.lock` and every page that states the version, refuses a version that is not `X.Y.Z` or is lower
than the current one, and prints each file it changed. The guide's step 3 runs that tool instead of a command that
wrote one fixed number.
