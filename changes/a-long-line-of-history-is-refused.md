### Fixed
- `scan --history` reads no line of git's output whole above 64 megabytes: such a line stops the scan with "could not
  scan: a line is over 64 megabytes, so the history is refused", and a history scan that stopped early (that line, or
  its time limit) now ends the command with a refusal, not a pass.
- The status page's count of what waits for the owner includes an infrastructure plan waiting for its yes, so the queue
  stops opening cards when plans and releases together reach the limit.
- A secret's name that is one long run of capitals, digits or hexadecimal is refused as too long to be a name, with
  words that do not call a long name a secret value; a token's shape in capitals is still called a value.
- `map` says "this is not a project" below a repository's top and in the kit's own folder; the owner's login listed as
  an approver is compared without its spaces and capitals; a refusal of an unknown settings key says to correct a
  misspelling first.
