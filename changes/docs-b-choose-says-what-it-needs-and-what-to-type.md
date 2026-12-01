### Changed
- `docs/COMMANDS.md`, `choose`: it refuses until the project is real (run set-up and answer real first; set-up needs `gh`
  signed in because it opens a pull request, and proposes the repository from the git remote named `origin`), and the
  command's argument is `this-computer` (with a hyphen) while the words to type back are `this computer` (with a space).
  `tests/test_commands_doc.py` holds the words and the refusal to `onboarding/choose.py` and `firstrun.py`.
