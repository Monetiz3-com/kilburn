The test of what a credential-named file holds now sees a secret value that starts with a dollar sign, a value in angle
brackets, a netrc login, a kube config's key, and a PuTTY key, and a file that cannot be read as text (binary, unreadable,
too large) is a credential file for a broad read. The command the guard prints to run without the files is itself allowed:
an exclusion is never a reading of the file, a pattern in it counts, and every holding file is named in one refusal with one
command that leaves them all out (git's any-depth form, or by folder past ten). A copy, a clone and an `xargs cat` of the
tree are broad reads. `.dockercfg` and `.htpasswd` are named; a `.tfvars` file counts by what it holds.
