### Changed
- One yes to the question about a project's own tracked tool settings covers a hook only when it is a plain test, lint
  or format command of a known tool (the package managers' `test` and `run test|lint|format`, pytest, ruff, eslint,
  prettier, tsc, go and cargo and the like), in plain ASCII words with no path, variable, substitution, redirect, chain
  or pipe. Each hook is shown with when it runs ("at the start of every chat", "before every use of a tool (Bash)") and
  the question says that a hook runs with the owner's own account. Everything else a chat in the folder would run or
  send (any other hook, helper and status-line commands, environment entries that run code or set an address or a key,
  plugins and marketplaces, named servers, folders opened to the tool, the sandbox switched off, an allow rule as wide
  as a shell) keeps the typed words, with a sentence that names it; a hook that names a file says to read it first.
  The second tool's hooks and settings and the project's servers file are read into the same question. A hook of a
  kind not known, a hook with no command and hooks that cannot be read each get their own sentence; a settings file the
  project does not track says so.
- The disk estimate counts the blocks a file takes (at least one) and the disk of the folder the work area is written
  in.
