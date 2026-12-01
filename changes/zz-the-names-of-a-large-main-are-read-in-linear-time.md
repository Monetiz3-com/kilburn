`plan open` and `names --yes` no longer hang on a large main: the pattern that tells where a sentence starts no longer
backtracks without end on a long run of markers (a ruler of dashes), an address is looked for from the start of a token
only, and the text before a word is looked at for 200 characters at most, so the names of a main are read in time that
grows with its size. What a group of names found is written down at once, so a run that is killed loses nothing, the run
may take five minutes before it stops and says how far it got, and it tells the owner at the start that it is looking up
the names. The plan's card is titled by PRD.md or requirement.md before any other file of the change.
The search of git runs with `--no-color`: with colour git hunts every match of a long line again and a long line never ends
(a main whose lines hold a common word thousands of times took minutes for one group). The lines git returns are read to their
first 2,000 characters and the clock is looked at between batches of 2,000 lines, so the budget holds inside a group too; a
name far down a very long line is asked, not trusted.
