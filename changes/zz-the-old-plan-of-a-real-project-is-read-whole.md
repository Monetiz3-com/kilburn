The old plan of a real project is read as it is. `factory oldplan take` reads the whole document in one run and reports
what it did not take whole: a line longer than two thousand characters (a table row or a paragraph) is quoted at its
first sentence with a pointer to its line in the kept copy, five line numbers and a count are shown and the whole list is
in a file the report names, and no line is dropped in silence. A table whose header calls a column an id is read as rows,
the project's own id kept beside the kit's, and the report says how many rows were taken and how many left; prose round
such a table, an HTML anchor and a heading are no requirements. `oldplan take` and `plan ids` make the same refusals,
and neither writes into a `docs/program/PRD.md` that is the project's own before it has said in a sentence what it would
write, where and how many lines, and the owner has typed the line again with `--yes` and said yes; the old document is
changed only between the two markers. `plan open` reads the owner's yes to names once instead of once for each name (two
thousand names took 772 seconds), and asks only about names and links that the change adds to what main already holds.
`plan check` says more than twelve problems by kind, with a count, the first three and one sentence of what to do for
each kind. The messages about `creates` now agree, `adopt` no longer says it wrote a record that a settings pull request
carries instead, and the cut-over says what to do with the settings pull request that is already open.
