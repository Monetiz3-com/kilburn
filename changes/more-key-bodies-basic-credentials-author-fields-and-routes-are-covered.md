The scrub takes a key's body alone when it is indented, in a YAML block, or an elliptic-curve or Ed25519 key, and an
`Authorization: Basic` credential; the pre-push step also reads the author and committer fields. The guard covers
`git diff-tree`, `diff-index`, `range-diff`, `cat-file --batch`, `checkout-index --prefix`, `find` piped into `xargs`,
`tar` and `zip` over a folder that holds a credential file, and reads the include and left-out globs of `rg`
and of the search tool. The threat model lists each route as covered, made harder or not covered.
