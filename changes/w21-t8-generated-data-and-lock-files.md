The plan check refuses a task that names a generated file, a lock file or a data dump (a data file of more than a
thousand lines), including through a folder or a pattern that takes one in, unless the task says in `regenerates` the
command that makes it again. A small settings or build file is not a dump and may be named. The refusal names the first
such file and how many more there are.
