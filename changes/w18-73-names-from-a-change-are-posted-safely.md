The merge job's "grader failed" comment on a task change posted the reason and the log tail raw inside a code fence, so a
branch or file name with backticks could close it and let the merger account post a live mention or link. Every kind of
change now goes through the one function that makes text safe to post (moved to leaks.py, page keeps the name), as do
the merge job's other refusal comments, the runner's step-error, spec-reason, refused-line and needs-a-person comments,
the monitor's alert, and the urgent card's text and file names.
