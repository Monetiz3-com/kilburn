### Changed
- `docs/COMMANDS.md`: the example blocks say "an example; the wording can differ" in place of "not checked by the test"
  (the test that held the mark holds the new words).
- `docs/RUNNER.md`: a section on what the owner asks for while it runs (`pause`, `first`, `other`, `pace`, `takeover`,
  `resume`, `roster`): read each pass, a hold or an order only, never a gate, a check, an approval or a card's own rule.
  A build-history test name is out of "The kit's git". `tests/test_runner_doc.py` holds the section to the code.
- `docs/FORMATS.md`: a section on the hand-over of a conversation (its two files, who writes them, the stale rule, the
  example the program writes). `tests/test_formats_doc.py` renders the example through the code.
