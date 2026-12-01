Set-up on an existing project now looks in the files git tracks for what looks like a secret, names the files (never a
value) and says the secrets must be rotated because they are in history. The code map's search lists a hit on a credential
file, or on a line that looks like a secret, with its place and without its text. The agent guard, which already refused
`cat` on a credential file, now refuses `git grep`, `git log -p`, `git show`, `git diff`, a recursive `grep`, `rg` over
hidden files and the search tool over a tree that holds one, unless the command leaves the file out; the threat model
says which routes are covered and which are only made harder.
