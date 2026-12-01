`tree` and `du` now join the commands the guard reads the paths of, so `tree -a ~` and `du -a ~` are outside the work area
where `~` is the owner's real home (in an agent's run `~` is the run's own folder, which the launch sets and a command may
not set elsewhere). A folder of the project's own named like a sign-in tool's folder (`.kube`, `.aws`, `.azure`, `.fly`,
`.bluemix`) is still closed to agents, and the refusal now says why and the way out: rename the project's folder or let
a person change the files. The note for tomorrow says a later rewrite replaces the kept copy.

A shell pattern or brace list inside the work area is now judged by the files it matches at the time, not by what it could
name: `cat [k].pem`, `cat k.p{e,x}m`, `cat *.pem`, `cat k*` and `cat ke*` are refused, naming the file, when such a
credential is there, and run when it is not; `ls build*` and `rm -rf build*` run unless `build.key` exists. A pattern over
10,000 files, or one that takes more than two seconds, and a pattern outside the work area are judged by what they could
name. A link that leaves the work area is not followed and is refused. A file created later in the same command is the
stated limit.

`env -u HOME`, `env --unset=HOME` (also behind `exec` and `sudo`) is refused as `unset HOME` is. A `cd` or `pushd` to a
folder the shell picks when the command runs (a substitution, a backtick, a variable other than `$PWD` and `$HOME`, a
glob) is refused, and so is such a path given to `rsync`, `mv` or `cp`, so the rest of the command is no longer judged
against the old folder.
