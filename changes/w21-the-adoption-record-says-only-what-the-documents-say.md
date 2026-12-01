### Fixed
- The adoption record (`factory adopt`) reads the requirements document before a status note (a note that sorts first
  no longer defines a requirement it only mentions); a state word inside a sentence ("users can mark a task as
  done") is no state, so two documents no longer disagree over it (a state is a table cell, a word after a colon or
  a dash, one in brackets, or what the id itself is said to be); a path a document names is looked for from the
  document's own folder, and an absolute path, a home path, a pattern, an address or an image tag is not a missing
  file; a key-shaped name is withheld from the record instead of copied into it, so the record passes the kit's own
  scan; and a failing install step (`grade_setup_cmd`) is reported as the install step, not as the project's tests.
