# The kit runs on Python 3.9, which a Mac ships as `python3`

The README, the first-hour guide and `pyproject.toml` promise Python 3.9, and the kit did not run on it: 77 failures in
the fast set under 3.9.25 (obtained with `uv python install 3.9`). By cause: `sys.stdlib_module_names` (3.10+), used by
the check that a test imports no code its build writes (about 70 failures, in `test_attacks_judge`, `test_attacks_audit`,
`test_agreed_points`, `test_setup`, `test_attacks_sf5`...): now a kept list of the standard library's names in
`mergejob.STDLIB`, the same on every machine; `tomllib` (3.11+), in `limits.py`: the package limit now reads the
`[project]` and `[project.optional-dependencies]` dependency arrays itself, one reading on every Python, and refuses a file
it cannot read in words (an inline table, a dotted or quoted key or header, or a multi-line string in `[project]` is refused, never read as "no packages"); `unittest -v` names a failed test as `test (module.Class)` on 3.9 and `test (module.Class.test)`
from 3.11, which made the flow table miss a red test: now both are read; `zip(strict=True)` in a test. The fast set is
green under 3.9 (1543 tests), and the full set under 3.9 passes in every module. A test now parses every file under
`scripts/`, `tests/` and `cloud/` as 3.9, and a second one searches `scripts/`, `tests/` and `cloud/` for a library name only a newer Python has
(`stdlib_module_names`, `tomllib`, `itertools.batched`, `datetime.UTC`...). The README's last section says that only 3.9
and the newest version were run. The test that a `pyproject.toml` change is refused without a TOML reader now checks that
it is counted the same with `tomllib` not importable. A unit test gives the flow table a 3.9-style failure line.

Round 2: the dependency reader is strict the other way round. It walks the file with a small scanner that knows strings (single-line and multi-line), comments and brackets, reads a header written with quotes or spaces as the name it spells, and reads a dependency list only when it is made of plain strings (no escape in them); a header or key it cannot read, an escape, an inline table in place of the project's lists, a dotted key at the top, or a list that is not closed is refused with the line named. Other tables are only walked to find the next header.

Round 4: a multi-line basic string whose content starts with a quote (`""""a"""`) no longer makes the scanner lose its
place: a quote that is not the start of a closing three is content, and a run of four or more at the close is refused.

Round 5 (the auditor's two): `tests/test_suite_split.py` now walks the annotations of every file under `scripts/`, `tests/`
and `cloud/` and fails for one written `A | B` in a file without `from __future__ import annotations` (it parses on 3.9, but
defining the function raises); planted cases cover a parameter, a return, a class attribute, a local (never evaluated), the
deferred file and a plain `a | 1`. And the second-collection-root check of the judging command reads a path after
`os.path.normpath`, so `tests/acceptance/T5/../../..` is a second root, not a path under the acceptance folder
(`tests/test_attacks_h2_round6.py`; the old `startswith` fails it).
