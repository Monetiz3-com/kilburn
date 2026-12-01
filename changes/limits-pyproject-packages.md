# Wave limits count packages added to `pyproject.toml`

A change that adds a name to `[project]` dependencies (or its optional dependencies) in `pyproject.toml` now counts as a
new outside package against its wave's `new_packages` limit, like `requirements*.txt` and `package.json`.

Where Python has no TOML reader (before 3.11) a change touching `pyproject.toml` in a wave with a package limit is
refused in words, never passed and never left to crash the grade.

A dependency file that cannot be parsed after the change is refused too, in words, rather than counted as no new packages.
