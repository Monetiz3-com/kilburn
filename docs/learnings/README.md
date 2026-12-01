# New learnings, one file per pull request

A pull request that adds a learning adds one file here, named after its subject (for example `merge-churn.md`), with no
number:

    Learning: **Short name.** What happened and the rule it teaches, in one or two lines.
    Where it stands: Covered, covered in part, project suite, or not covered, and by which check.

A release runs `python3 scripts/factory.py fragments render`, which appends one numbered row per file to the table in `docs/LEARNINGS.md` (in file-name order, after the highest `L`
number) and removes the files. CI refuses any other pull request that edits `docs/LEARNINGS.md`, a learning file that carries its own number, and a
change to or deletion of a learning file already on main.
