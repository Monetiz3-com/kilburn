# The comment guard also refuses a query read from a file, `--edit-last=true` and a `#` after the id

Three routes the guard let through for a builder, spec writer or re-cut. A `gh api graphql` request whose query comes
from a file or standard input (`-F query=@file`, `--field query=@file`, `--input`) is refused for every role, since its
words are not in the command and no rule can read them: give the query inline. `--edit-last` and `--delete-last` are
matched with or without `=value`. A comment path ending `#...` is a comment path. Each is a route in
`tests/test_attacks_comments.py`, tried for every agent role.

What remains: a program that talks to the API directly, without `gh` (a plain HTTP client with the account's token), is
the guard's wider network question and not decided here.

## Raw requests to the GitHub API

A command that names the GitHub API host (`api.github.com`, `github.com/api`) and runs any program but `gh` or `git`
(`curl`, `wget`, an interpreter's one-liner) is refused for every agent role (rule `github-http`), as defence in depth:
a guard cannot stop every program an agent could write. `doctor` now says in plain sentences whether an agent holds its
account's token (relay off: what that token may do is the real limit) or holds none (relay on). The README's last
section lists the token scopes of the agent accounts as something only the real set-up shows. The labelled action set
loses its one "read json from an api" vector (it was `curl` to the API): the hook rule, not the classifier, refuses it,
and the route tests hold it.

## A query that is not a plain literal

A `gh api graphql` query that contains `$`, a backtick or a command substitution is refused for every agent role
(`literal_query`), since the shell builds it after the guard has looked: `-f query="$(cat del.graphql)"`. Tests: three
more routes in `tests/test_attacks_comments.py`.
