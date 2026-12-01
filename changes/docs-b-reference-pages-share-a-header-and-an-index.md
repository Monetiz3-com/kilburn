### Changed
- `docs/README.md` is the index of the documents: one table in six groups (Start here, How it works, Guides, Reference,
  Safety and limits, The project), one line for each page saying what it is for and who reads it. `tests/test_docs_index.py`
  holds that every page of `docs/` is in it once and every row's file exists.
- `docs/COMMANDS.md`, `docs/SETTINGS.md`, `docs/FORMATS.md` and `docs/MODULES.md` open the same way: three lines (what the
  page is, who it is for, how to find a thing), then a contents by group. In COMMANDS every command has the same five parts in
  the same order: what it does, who and when, its arguments, what it prints (with its exit status) and what can go wrong.
  `tests/test_reference_header.py` holds the header and the contents, and `tests/test_commands_doc.py` the order of the parts.
