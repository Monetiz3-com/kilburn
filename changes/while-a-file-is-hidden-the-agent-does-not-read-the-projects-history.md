While any file is hidden from a run, the guard refuses the ways git reads the project's history (`show`, `cat-file`,
`archive`, `blame`, `format-patch`, `bundle`, `clone`, `rev-parse <rev>:<path>`, `log -p` and its kin, `diff` and `grep`
given a revision or `--cached`) and a read of the files that name what is hidden; `git status`, `git diff` of the work
tree and `git log --oneline` stay. Hiding is advice to a tool that loads instruction files by their place.
