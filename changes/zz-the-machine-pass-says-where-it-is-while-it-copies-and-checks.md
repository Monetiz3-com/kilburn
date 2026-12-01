`factory machine --once` on a large project no longer goes half a minute without a line. While it copies the project to
grade a change, and while it runs the checks of one, it says "copying the project to grade change #N: X of Y files (S
s)" and "running the checks of change #N (S s)" at most every ten seconds, from the step itself; a quick step says
nothing, and a command that is not a machine pass says nothing.
Its lines also reach a pipe the moment they are said (the command's output is line by line), so a chat or a script
that reads the output sees them as they come, not all together at the end.
