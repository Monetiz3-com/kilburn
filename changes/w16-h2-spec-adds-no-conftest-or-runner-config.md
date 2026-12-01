# A spec may not add a conftest, a plugin or a runner configuration file in an acceptance folder

These files can set the exit status of the acceptance tests (a `conftest.py`, a pytest plugin, `pytest.ini`, `tox.ini`,
`setup.cfg`, `pyproject.toml`), so the spec grade refuses a spec that adds one inside an acceptance folder; the spec-check
skill says why in one line. `tests/test_attacks_h2_round6.py` drives seven names through the spec grade's real entry;
turning the refusal off fails it. The refusal of a judging command now says "uses <word>, which is not the project's test
runner or is an option that runs code instead of the tests", since the word at fault need not be the first. In
`judge_problem` the two runs with passing stand-ins are one local function.
