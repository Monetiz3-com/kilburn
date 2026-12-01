# Changes, one file per PR

A PR never edits `CHANGELOG.md`: it adds one file here, named after its branch or task (for example
`kit-merge-train.md`), with the usual headings:

    ### Added
    - What this PR adds, in one or two lines.

Two PRs that change different code then never conflict, so merging one never voids the approval of another. A
release runs `python3 scripts/factory.py fragments render`, which folds every file here into `CHANGELOG.md` and
removes them; CI (`fragments` job) refuses any other PR that edits `CHANGELOG.md`.

The check verifies a release rather than trusting it: a release PR only deletes files here (or under
`docs/learnings/`) and changes their output, and each output must equal exactly what `render` makes on the merge base.
Files here are add-only: no other PR may change or delete one that is already on main.
