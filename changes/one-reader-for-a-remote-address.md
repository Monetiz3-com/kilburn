### Changed
- One reader of the folder's `origin` address serves the repository check and every stop that compares it: a trailing
  slash, `.git/`, the host in capitals, a query, an ssh host alias, an scp-like address and any host give the same
  `owner/name`. An address that is there and cannot be read stops with "I cannot read this remote: <it>" instead of
  being passed over; a folder on this computer names no hosted repository and is not stopped.
- `init` refuses a shallow clone, whose count of commits says nothing, with its own sentence. A folder holding only the
  kit's own folders (`.factory`, `.claude`, `.codex`, `.agents`) counts as empty, and a bare repository has its own
  sentence instead of "run `git init` here".
