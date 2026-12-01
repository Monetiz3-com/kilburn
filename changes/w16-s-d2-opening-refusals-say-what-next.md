# The refusals of opening a change say what to do next and the command to run again

Opening a plan or lessons change refused three ways with a bare line: a second change that waits, files that are not the
change's own, and nothing changed. Each now says what to do (your edits stay; put the other files back or keep them for
a change of their own; which files to edit) and names the command to run again (`factory plan open`, or
`factory plan open-lessons` for the lessons file). Tests in `tests/test_plan_card.py` call the real opening; taking the
next step out of a message fails the matching test.
