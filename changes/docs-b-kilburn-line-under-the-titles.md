### Changed
- The reference pages (`docs/COMMANDS.md`, `docs/SETTINGS.md`, `docs/FORMATS.md`, `docs/MODULES.md`), the skills, architecture
  and packs pages and the docs index carry the product's name and tagline as the one line under their title, exactly as
  `docs/POSITIONING.md` has it, and say in their opening what Kilburn is and what the page is for. Each is added to the list in
  `tests/test_doc_positioning.py`, and `tests/test_reference_header.py` expects the line before the page's own three lines.
  A word the positioning test refuses was taken out of the `records_dir` row.
