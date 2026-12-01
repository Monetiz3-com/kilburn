# Credential file names and closed folders are matched without case

On a Mac's disk `.ENV`, `.NETRC`, `~/.Git-Credentials` and `~/.CONFIG/gh/hosts.yml` are the real credential files, and
the guard let a plain `cat` of them through. The one credential judge now ignores case, and the closed folders (the
kit, the runner's files, the records, the approvals, the hidden checks) are compared without case, in a path, in a
pattern and in the text of a command. The places an agent may write (its worktree, the temporary folders) are still
judged exactly.
