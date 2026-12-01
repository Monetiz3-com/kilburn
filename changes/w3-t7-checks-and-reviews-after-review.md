### Fixed
- The marker rule also covers a review sent from a file (`--input`, refused), with a query string, as the submission of
  a pending review (`.../reviews/<id>/events`) or with an explicit method; only an explicit read is let through. The
  prompt tells agents to keep `\n` as the two characters.
