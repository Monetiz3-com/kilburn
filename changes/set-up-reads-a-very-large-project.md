### Fixed
- Set-up's look for secrets in the files a project tracks runs about ten times faster on one core (a name fold and
  patterns for names, hosts and addresses that the look never used no longer run on every file) and spreads over four
  processes; it prints a line of progress to stderr, is bounded by `tracked_look_seconds` and `tracked_look_bytes`, and
  says how many files it left unread (not text, too large, not openable, never opened at the time limit) and that
  "none found" stands only for the files read.
