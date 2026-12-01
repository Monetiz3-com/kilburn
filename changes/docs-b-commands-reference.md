### Added
- `docs/COMMANDS.md`: every command and sub-command of `factory`, grouped by the step of the process: what it does,
  who runs it, its options, a real example with its real output, its exit status and what it refuses.
- `tests/test_commands_doc.py`: walks the command line's own parser and holds the document to it (every command,
  option and allowed word is there and nothing else is), checks each section has the same parts, and runs the
  examples that need no network to see the document shows what they print.
