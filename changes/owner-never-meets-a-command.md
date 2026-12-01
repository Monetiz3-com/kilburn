### Added
- `words.unfit` finds what an owner should never meet in a message: a command or code in backticks, a command flag,
  a hash, a label name, a setting's name outside brackets, and a send to GitHub to read raw text. The owner-messages
  tests now hold every line of each message to it, not only its first words.
- A halted team and a halted merge job are page items with one choice each, "Start again". The owner's press is a
  record like any other: the machine lifts that halt on its next pass, even while the merge job is halted, and a
  press made for an earlier halt, or by anyone who is not an owner, lifts nothing. The raw reason stays in the halt
  file; the page shows what it means.

### Changed
- A parked card names its choices in words and tells the owner to choose on the page; the terminal form is gone.
- The card the page lists as held no longer sends the owner to GitHub to read its last comment; it says the card
  carries on by itself and that the page offers a retry or a drop if it waits past its deadline.
- The comment of a halted merge job, the message of a missing skill, a failed check of the owner's own and the
  cut-over's way back are said in words, with no command or hash.
- The page's spec freshness lines show file names plainly.
- The merge job reads the owner's choices on every pass, not only when it is not halted.

### Tests
- `tests/test_attacks_owner.py` holds H9's attacks, driven through the page and the machine pass.

- The plain-words check also refuses a send to GitHub by any verb ("approve the pull request on GitHub", merge, review,
  press, go to) and a raw command line (a script run by python3, sh or bash, a `./` path); the page's first line is now
  "Written from the latest version of main (<version>)." with the version in brackets.
- The check for a send to GitHub also catches "press Approve on the PR", "click Merge", "merge PR 12", "visit the pull
  request", a pull request web address and "approve it in the GitHub app".
