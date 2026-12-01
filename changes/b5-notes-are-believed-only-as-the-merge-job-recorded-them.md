# Notes are believed only as the merge job recorded them at the head

The grade of a build or spec records the `Notes:` lines it checked, in its own comment for that head (the same comment
the plan check's notes use, with a mark of its own). The reviewer's prompt carries those recorded lines inside the
untrusted block, and the notes proposal is built from the recorded lines of the head that landed, never from the pull
request body. A line the builder adds to its body after the grade is therefore in neither the reviewer's prompt nor the
proposal.
