# The build needs a test result line for each added test, and a spec adds no file the runner loads by itself

A spec added `tests/acceptance/T5/__init__.py` that exits 0 when `src/feature_done.txt` exists; the build added only that
file, the build-time run of the added test imported the package, exited before any test ran, and the guard took the
silent exit 0 as a pass: "#1 merged". Two changes. (a) The build-time run of each added acceptance test must show the
runner's own result line (`acceptance_ran_patterns`, as the spec grade requires): an exit 0 with no test result is a
failure. (b) The spec grade refuses a spec that adds, in an acceptance folder, a file the runner or interpreter loads by
itself: `conftest.py`, a non-empty `__init__.py`, `sitecustomize.py`, `usercustomize.py`, a `.pth` file, a plugin, or
runner settings (`pytest.ini`, `tox.ini`, `setup.cfg`, `pyproject.toml`); tests, empty `__init__.py` files and helper or
data files a test loads by name still pass. `tests/test_attacks_h2_round6.py` drives both through the spec grade and the
merge job: dropping (a) fails the build-time case, dropping (b) fails the spec-grade cases.

A build may also never add or change an `__init__.py` or a `conftest.py` in an acceptance folder or any parent of it up to
the top of the project, whatever its paths say (reviewer 2: a wide-path build added `tests/__init__.py` that exits 0);
a package file under the build's own code (`src/pkg/__init__.py`) still lands. Not built, and said so: the kit runs
acceptance tests through the project's own runner, so code under test that ends the process or prints the runner's own
result line can still pass the acceptance run. The guard is the other side's review of every build and the hidden checks:
`skills/flow/build-check.md` and `review.md` tell the checker where to look (a test holds the line there),
`THREAT_MODEL.md` lists it under what the acceptance run cannot stop, and the README's last section lists it as item 20.

Last rule (reviewer 2, by the coordinator's ruling): a build may not add or change a top-level module, a `.py` file or a
package folder at the top of the project or at the top of a source root, whose name is a standard-library module or the
test runner's own module (`unittest`, `pytest`); a root `unittest.py` would shadow the runner. The names are a kept
list of the standard library's top-level modules for Python 3.9 to 3.13 in `mergejob.STDLIB`, so the verdict is the same
on every machine. A build adding `src/pkg/json_utils.py` still lands. The same list replaces `sys.stdlib_module_names`,
which Python 3.9 does not have.

The auditor's last two forms: a judging command may not give the runner a configuration (`--config*`, `--rootdir`,
`--confcutdir`, with `-c` already refused), and may not name a place outside an acceptance folder that exists in the
checkout (`src`, `tests`, `.`: a second collection root runs what the build writes). Both are in the wrapped forms of
`tests/test_attacks_h2_round6.py`; removing either fails its case.
