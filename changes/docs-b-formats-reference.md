### Added
- `docs/FORMATS.md`: the kit's formats, each with who writes it and who is believed for it: the task manifest and
  contract, the plan and wave files, the card (labels, state comment, marks), the statuses and their makers, the
  approval and decision records (fields, signing, store), `page.json`, the as-is record and the heartbeat and other
  marks on the page issue; each with an example from a run or run through the code's own checker.
- `tests/test_formats_doc.py`: holds the page to the code (field names, labels, status contexts, record fields and
  values, mark names, the keys of `page.json` and of the as-is record) and runs every example through the code.
