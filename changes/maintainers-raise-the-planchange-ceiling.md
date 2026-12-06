### Changed
- `CONTRIBUTING.md`, rule 5: `planchange`, a package main does not have yet, takes a further raised line before its
  first landing, by the maintainers: 200 lines, so the plan change's commit is built with git's plumbing alone (no
  checkout, no index, no temporary branch) and a stop mid-run leaves the owner's branch and files as they were. The
  core's own line is not touched.
