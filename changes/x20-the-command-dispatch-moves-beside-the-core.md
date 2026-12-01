The part of the command line that maps each command's arguments to the calls that carry it out, and prints the result,
moved from the core's `main` to `scripts/commandline/dispatch.py`. Nothing about what a command does or exits with
changed: the core still refuses first (the owner's commands, settings that cannot be used, a repository that is not
set) and passes the account choices in; a table test pins every exit code and first line of the refusals.
