# The shell-built-name rule also covers a redirection target and more readers

`cat < ${f}v`, `cat <<< ${f}v` and a loop fed by `< ${f}v` built the name in the redirection, which the first rule did not
look at: a `$` or backtick in a read redirection is now refused with the same plain line. The reading commands now also
include rev, paste, dd, jq, iconv, fold, column, vim, vi, nano, view, source, `.` and ln, and git's show, cat-file, diff,
log, blame and archive (a commit message with `$(...)` still passes). A list of readers stays, because an agent's
commit message and a test command legitimately hold `$(...)`.
