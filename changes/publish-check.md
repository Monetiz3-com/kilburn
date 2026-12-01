### Added
- `factory publish-check`: what would go out if this repository were published. It reads the tracked files (never
  what is only on this computer) with the kit's own scanner and reports names, paths on a computer, hosts, addresses,
  session ids and secrets, redacted; it looks at the commits (more than one is not a snapshot; an author or committer
  address that is not a private GitHub address is refused). It prints what it found and changes nothing; it exits
  non-zero when it found anything.
- `docs/PUBLISHING.md`, for the owner, in plain steps: publish a clean snapshot of the finished tree as a new
  repository with one commit rather than switching the working repository to public; what a snapshot keeps and leaves
  behind; how to check it; what to switch on afterwards. A test runs the snapshot commands once into a scratch folder.
- `publish-check --terms-from DIR`: the owner's private names live in the untracked `.factory/local-leak-terms.txt` of the
  working repository, which a snapshot does not copy, so the check reads them from there. With no list of names at all
  it refuses to say "clean". The document's check step is a command block a test follows, with a planted name only
  the working repository knows. `git archive` leaves out `export-ignore` files; the document says so.
