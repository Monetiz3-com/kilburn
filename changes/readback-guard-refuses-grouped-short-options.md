### Fixed
- The read-only guard of the role that reads a change back refuses a group of short options given to `gh api`
  (`-iXPOST`, `-if body=x`, `-iH ...`): gh reads such a group as separate options, so it could hide a write or a header
  the guard did not see. Each short option given on its own, and a joined `-Hname:value` header, are judged as before.
