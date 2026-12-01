Every text the kit sends to GitHub (a status description, a comment, an issue or pull request title and body, a
commit message, a label, a review, and what an agent posts through the relay) now passes one function that replaces
anything that looks like a secret. Before, a credential printed by a failing test reached the commit status
unredacted, while the comment about the same failure was withheld. A file's own text is not touched there: the scan
of the diff judges it.
