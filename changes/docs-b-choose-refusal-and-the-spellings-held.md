### Changed
- `docs/COMMANDS.md`, `choose`: the refusal for a project that is not real says to run set-up and answer real in the project's
  folder with `gh` signed in (the words of `onboarding/choose.py`); the paragraph is wrapped to the page width again.
  `tests/test_commands_doc.py` runs `choose.typed` on the spellings the page says it takes (space or hyphen, any case).
