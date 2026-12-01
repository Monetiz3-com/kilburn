# Notes about the code: what a card learned about some files, kept in `.factory/notes.md`

A builder or spec writer may add up to three `Notes:` lines to its pull request body, each `Notes: <fact under 160
characters> (files <paths>; commit <sha12>)`. The merge job refuses a line not in that form, a path that is not there at
that commit, a commit that is not in the pull request's history, and a fact the leak scan or the page's `safe` would hold
back. The reviewer's build check confirms each against the diff. After a card lands, its notes are proposed as one change
of the lessons kind that touches only `.factory/notes.md` (a change touching both it and the lessons file is refused),
which lands with the owner's approval; the owner sees "N notes about the code are waiting for you". At most 20 notes for a
two-level path prefix and 200 in all, the oldest dropped first. A note is given to an agent only inside an untrusted
block, for a task whose paths its files fall under, read from main; one whose file changed on main since its commit
(by the file's contents in git, never a date) says "may be out of date", and one whose file is gone is left out.
