The guard finds a named command behind the wrappers that only carry it: a shell's `-c` with any other flag letter
(`bash -lc`, `sh -ec`), `timeout`, `stdbuf`, `ionice`, `flock`, `watch`, `chroot`, `busybox`, `env -S`, a shell keyword
or brace group in front of it, and a `$'...'` word. The program's name is read in lower case. A command reached by a
substitution, a variable, a here-document piped to a shell, a copy of the program under another name, `find -exec`, a
git alias or an interpreter's one-liner is made harder, not closed. A refusal stops that one command and parks the task;
it does not halt the team.
