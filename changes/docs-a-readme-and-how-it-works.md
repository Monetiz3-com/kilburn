### Changed
- `README.md` rewritten from the top down to its last section: what the kit is and for whom, the flow in one line
  with a diagram, the steps as one table (who acts, what comes out, what stops a bad result), what it does for the
  owner, the ten faults it is built to prevent, an honest comparison of design, the demo, what it needs, where it
  stands (built, tested, reviewed, simulated, landed, not yet run for real), a map of the documents, licence and
  contributing.

### Added
- `docs/HOW-IT-WORKS.md`: the long form: set-up, each step in depth, the ladder, release and rollback, the change
  path, unplanned and urgent work, adopting a half-built project and the cut-over, practice and real mode, where the
  checks run, the page.
- `tests/test_documents.py`: the README's steps table has the flow table's ids and names in order; every figure it
  gives for the build is in the build ledger; the version it states is the kit's; it says nothing has run for real;
  its ten faults are the first ten of `docs/FAULTS.md`, in order.
