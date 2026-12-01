A builder can no longer approve a change with `gh api .../reviews -F event=@file` (a value read from a file cannot
be checked), and `gh pr edit` is held to a title and a body: labels, the base branch and reviewers are refused,
because the flow reads them.
