### Changed
- Nothing that decides what happens next lives only in a local file. A step that keeps raising an error is counted on
  the card: one `Factory step error` comment each, until a `Factory step ok`; the third in a row puts the card in its
  named wait, kept in the card's state. A usage limit or a sign-in that holds a whole model side is kept in the state of
  the card that hit it (`side_wait`) and read from GitHub on every pass; the page shows it on every card of that side.
  The files `.factory/step_errors.json` and `.factory/side_waits.json` are no longer written or read, and a test
  deletes the whole local folder between the passes of the end-to-end walk and expects the same result.
- One card that cannot be read or written (GitHub fails for it alone) never stops the pass over the other cards.
