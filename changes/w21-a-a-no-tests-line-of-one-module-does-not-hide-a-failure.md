# A "no tests" line of one module does not hide a failure of another

`acceptance_empty_patterns` (data of a profile): the lines that say no test ran in one part of a project, such as the
other modules of an aggregate build. They make a run "did not run" only when no passed or failed line shows anywhere in
the output; a named failure beside them is a failure. A crash, a compile error or a missing class stays in
`acceptance_norun_patterns` and decides as before.
