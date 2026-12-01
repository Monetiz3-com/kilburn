# The words for what the acceptance run cannot stop name the runner's own configuration

The auditor showed that a project's existing `pytest.ini` with `addopts = -p src.plug` lets a build add that plug-in under
`src` and turn a failing test into a pass. The kit cannot stop it (no code was added); `skills/flow/build-check.md`,
`skills/flow/review.md` and `THREAT_MODEL.md` now say "a file that the test runner's own configuration loads" beside the
two cases already named, and `tests/test_flow_skills.py` pins the words.
