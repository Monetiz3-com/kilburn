# The acceptance-line check no longer reads a slash in a sentence as a command

- A word with a slash counts as a command only when it is a path to a script: `./run.sh` or `../tools/verify.py` (a name must follow the slash), or a file under `bin/`, `scripts/`, `tools/` or `ci/` that has a script extension or an executable-looking name (`bin/verify`). An absolute path counts only as the first word inside backticks, or when a spec names an existing file of the project. "GET /api/orders returns 200", "visit /health", "the page is in /tmp", "see ../ for details" and "see scripts/README" name nothing.
- `spec/` counts as tests only in the Ruby shape (a `_spec.rb` file, or a file under a `spec/` folder at the root), and a `TestCase`-style class name needs a method after it (`TestCase.test_total`); a Go test name such as `TestMain` still counts.
- A backticked command with `;`, `&&` or `|` is read by its first command: `` `pytest; echo $?` `` names a command.
