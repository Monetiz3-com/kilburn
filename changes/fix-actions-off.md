### Changed
- The kit's own CI workflow starts only by hand (`workflow_dispatch`), no longer on every push and pull request. The
  owner has decided against paid GitHub Actions minutes; the checks in `CONTRIBUTING.md` are run locally until the
  project's own checks machine exists.
