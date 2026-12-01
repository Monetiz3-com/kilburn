Set-up now ignores `.factory/state/`, where the code map is kept, so an agent's `git add -A` in a project cannot
commit it and so stop every later map build. Every line of the ignore list is now held by a test through real git
(one file per line, written by hand in the test), and each line's removal was run and fails it. None was removed:
the lines serve `.gitignore`, which `plan.changed_files` does not replace. The code map's own folder carries a
`.gitignore` too: it protects when the project's `.gitignore` is missing or older than this set-up.
