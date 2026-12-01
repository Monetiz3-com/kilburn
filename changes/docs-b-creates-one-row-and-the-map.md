### Changed
- `docs/FORMATS.md`: one `creates` row, which says when a path that names no file is refused (the code map is in use:
  on an adopted project, and on a new one once `main` holds source the reader reads) and that until then it is accepted.
  `docs/SETTINGS.md`'s `map` row says the same words. `tests/test_formats_doc.py` runs `codemap.on` against real
  repositories to hold both pages to what the code does.
