The search of names on a main too large to read whole now works in pieces below git's limits: a pass of git is a group
of names over a chunk of the files, and a pass git cannot finish in its time is cut in two (the names, then the files)
and tried again at once, so a main on which git is slow no longer fails on every run; names whose capitalised words main
does not hold are ruled out in one pass, so a plan that repeats thousands of names goes to the end in one run instead of
asking to be run again; and one rule says which files count (not over a megabyte, in no vendored folder, not a lock
file), for a main read whole and a main searched by git alike, so a name only in a large file is asked on either.
