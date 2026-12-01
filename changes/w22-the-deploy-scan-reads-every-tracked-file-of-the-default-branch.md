### Fixed
- The scan for what can put a project live reads every tracked file of the default branch as the origin holds it, at any
  depth and in any folder, not the checkout: a deploy action named for it, other services' files, a Dockerfile, a
  compose file, a terraform or cluster file, a workflow's environment or cloud token, a script with any ending, and a
  push to a remote that is not origin are found. When more files hold a candidate than can be read, it says "not read:
  N" and a bare "no" stays unproven. The owner's typed answer is kept against the files that hold a sign, and their
  number: a version bump of a file that holds none leaves it alone, and a script that moved or went unfound makes the
  question be asked again.
- An address that cannot be read is no longer printed with its user name and password, and a login is never taken for
  part of a repository's name.
- A folder whose tool folder holds the owner's own hooks or settings is no longer called empty: only the kit's skills
  there are the kit's. More tools' old instruction files are held (`.clinerules`, `.roo/`, `.aider*`, `.continue/`,
  the local instruction file, `AGENT.md` and `CONVENTIONS.md`).
