### Fixed
- `docs/PUBLISHING.md` step 3: setting the release's version is one command that reads the current version from the
  code, sets the new one in `pyproject.toml`, `scripts/sfk/__init__.py` and `uv.lock`, and finds every tracked page
  outside `changes/` that says "Version X.Y.Z." and changes it there. Before, the step changed two files and left the
  README and the PRD on the old version, and a document test failed on the tree to be published. The step now says
  how to check the version and to publish only when the document tests pass.
