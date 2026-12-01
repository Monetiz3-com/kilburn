### Changed
- `tests/test_formats_doc.py` runs the functional-specification sentences of FORMATS and COMMANDS through `factory plan ids` and
  `plan check` on a real repository: a table is one requirement, a fenced block belongs to the sentence before it, and a
  part that cannot be placed is named and refused until `<name>.not-requirements.json` says it is not a requirement.
