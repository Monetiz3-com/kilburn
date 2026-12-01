### Added
- One file per PR for shared files (K1, FK-710): `factory fragments check|render|table` and
  `templates/workflows/factory-fragments.yml`. A PR adds its own file under `changes/` instead of editing
  `CHANGELOG.md`, and the check refuses a PR that edits a shared file. Only a release PR may, and the check verifies
  it: it only deletes fragments and changes their outputs, and each output must equal exactly the render of the
  deleted files on the merge base. Fragments are add-only. New learnings are unnumbered files under
  `docs/learnings/`, numbered into `docs/LEARNINGS.md` at release. The kit's own plan rows moved from
  `docs/DESIGN.md` to one file per task in `docs/plan/`, printed with `fragments table docs/plan`.
