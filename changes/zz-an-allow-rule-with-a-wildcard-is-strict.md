In set-up's question about a project's own tool settings, an allow rule is covered by the one yes only when it is one exact
command with no wildcard on the allow-list (or `Bash(git status:*)`), so `Bash(git diff:*)`, `Bash(go test:*)` and the
like, which allow any arguments, are the strict stop (one sentence, the count of the others). A read, glob or grep
rule on a credential file, the git folder or a sign-in folder, on every file here (`**`), on a backslash path, or
through a tracked link that leads outside the project is strict too; an environment value that is empty, `.` or `..`
is strict. Doctor's progress lines come only when a step has taken more than three seconds.
