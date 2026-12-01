### Added
- The owner's approval cannot be written by anyone else. On the machine path a record carries a signature made by the
  approval function with a key held by the cloud key service (it never leaves it), over the item, the exact version, the
  value, who and when. The machine holds only the public half (`approval_public_key`, named in the config on main) and
  checks each record with the system's own `openssl`; a record with no signature, a wrong one, or a signature copied onto
  another version is refused with its reason on the page. The template creates the signing key, lets only the approval
  function use it to sign, and prints the command that gives the owner the public half.
- On the owner's own computer, where there is no function, the record is written by one command
  (`factory approve-local`) that the agents' guard refuses and whose folder is closed to them; the record is marked
  `local`, the page says "your approvals here are local, not signed", and `doctor` says which of the two strengths is in
  force.
