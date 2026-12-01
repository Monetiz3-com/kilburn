### Changed
- On a project whose branch is `master` (or anything but `main`) with the `main` setting left at its default, the
  commands that read main (plan, change, queue, run, page, health, adopt, merge-job, machine, summary) now say, once and
  in plain words, that the branch the settings name does not exist in this repository, which branch is its default, and
  which setting to change, instead of `plan check` blaming the code map. Set-up finds the default branch from origin
  and writes it as `main`, and says so, when it is not `main`.
