# The practice-mode forms the guard does not stop are listed in the threat model

The shell-built-name rule covers the arguments and the input redirection (`< ${f}v`, `<<< ${f}v`) of the reading
commands the guard knows. The reader list is not widened further. The threat model's practice-mode entry now says in plain
words what is not stopped: a name built by a program or tool the list does not know (rev, paste, dd, jq, source, an
editor, `git show`, an interpreter running an agent's own script). Only real mode's container stops intent.

This replaces the wider reader list that the note on redirections and more readers described: the extra readers (rev, paste,
dd, jq, iconv, fold, column, editors, source, ln) and git's read subcommands were taken out again; only the redirection
rule stays.
