# A committed link is judged where it physically resolves

A committed link is now judged by the walk of the tree by real path, run once when the tree is made and before any
command or read, not by its text: `..` after a link component is physical, so a chain of links that is each inside the
tree by its text can reach the tree's parent and a host file beyond it. Every read of a tree file in the merge job goes
through `tree_text` (the no-follow read; a link that stays inside the tree is read where it points), and a static test
fails when a raw read of a tree path appears in `mergejob.py`. A link found by the kit's own no-follow read or write is
a refusal of the job, and the restore of the stubs does not mask a refusal already in flight.

The other places that make a checkout of a commit and read or write in it judge its links the same way before they do:
the plan check of a ref (a link out is the answer, nothing is read) and the lessons tree (nothing is written through
a link of main). A test names every maker of a checkout and fails for a new one that neither judges nor says why it
need not. A link to a real file whose name begins with two dots is not taken for a climb.
