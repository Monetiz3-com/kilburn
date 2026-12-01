### Changed
- `docs/PUBLISHING.md` follows the guide form: the header line and one opening paragraph (what the page does and
  for whom); "What you need" joins "Before you start"; the six steps are numbered, from making the snapshot to the
  checks on the new repository's page; "If something goes wrong" gathers what to do when the check or the new page
  finds a fault; "Next" is the release after the first real run. The "Why not just make this repository public"
  heading is gone, its paragraph now opens "What a snapshot keeps". No command changed. `tests/test_publish_check.py`
  finds the three sections it reads by name with or without their number; what it asserts is unchanged.
- `docs/PUBLISHING.md` meets the guide form and leaves the waiting list of `tests/test_doc_structure.py`.
