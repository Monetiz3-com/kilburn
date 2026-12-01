The guard refuses an agent's tools and commands the folder that holds the run's own copy of its model tool's sign-in
(the tool process itself reads it; the agent's commands may not). That copy no longer holds a stored API key, which
never expires, besides having no refresh token; a tool that then cannot sign in is reported as not signed in. The agent's
tool holds the owner's short-lived sign-in for that one tool; a program the agent writes and runs is not stopped from
reading what its user can read.

The words of a command that name a place it reads from (git's `-C`, `--git-dir` and `--work-tree`, what `git clone`,
`fetch`, `pull` and `archive --remote` copy from, what `rsync` and `cp` copy, what `source` and `.` run, what `readlink`
follows) are judged as reads, so another project's history is not reached by them. A read may reach only the few files of
`/etc` a program needs (not the ssh folder, the private certificates, the password and sudo files), and a Glob is judged
by the fixed front of its pattern.
