A search of the tree, a diff or a pattern no longer stops everyone because a project tracks an `.npmrc` of plain settings
or a public certificate: a tracked file with a credential-like name is a credential file for such a read only when it holds
a secret (the kit's own patterns, a private key block, or a setting with a secret value that is not a reference to a
variable); an untracked or ignored one stays one whatever it holds. A refused search now says the command to run without
the file, written out (`git diff -- . ':!.npmrc'`), and is a refused command, not a halt of the team. A named read of such
a file is as strict as before and still halts.
