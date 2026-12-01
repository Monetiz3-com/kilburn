# A `$` expansion or a substitution in a reading command's argument is refused in an agent's command

`f=.en; cat ${f}v` and `cat $(ls | grep en)` built a hidden file's name in the shell, where the guard cannot read it.
By the one rule already in force (a command that cannot be read as plain words is refused where it could name a hidden
file), a `$` or a backtick in an argument of a command that reads files (cat, head, tail, grep and the like, ls, find,
sed, awk, cp, tar) is refused with the same plain line, "name the file you mean". `ls src/*.py`, `grep -n '$x' file`
(the pattern) and `echo $PATH` still pass. A practice project still has no guard against a program the agent writes.
