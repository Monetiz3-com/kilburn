### Fixed
- The kit's own workflow file ran a script that had been removed, and jobs for parts that no longer exist. It now
  runs the fast set on every supported Python, every test and the demo once, the lint and the privacy scan. It is
  still started by hand only; a test holds that no workflow of the kit has a schedule or an automatic trigger and
  that every script a workflow runs exists.
