`factory plan open` now looks for a secret or a private word in the plan files before it pushes anything. If it finds
one it stops, says which file, pushes nothing and tells you to take it out and run the command again. If a plan's
scan fails on GitHub while its other check passes, the page now says that a secret or private word was found, instead
of "the grade failed" with no reason.
