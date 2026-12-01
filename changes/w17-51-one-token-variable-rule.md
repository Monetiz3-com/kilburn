# One rule for a token variable, in the hook, the classifier and the reviewer's scan

The rule was written four times with four word lists: the hook read `$DB_PASSWD` but not `os.environ['DB_PASSWD']`, the
classifier read neither `PASSWD` nor `APIKEY` nor `os.environ`, and the reviewer's scan had its own list. There is now
`common.TOKEN_WORDS` and `common.TOKEN_VAR` (`$NAME`, `${NAME}`, `os.environ['NAME']`, `os.environ.get('NAME')`), used by
all three. The hook also judges the whole command, because its split on `(` cut `environ.get('NAME')` in two, so that
form had never been read. `tests/test_w17_path_reading.py` (`OneTokenVariableRule`) drives six spellings through all
three, and checks that `$HOME` and `os.environ['HOME']` stay allowed. Removing `PASSWD` from the word list, or the whole
command from the hook's check, fails it. Lines before → after: 20,848 → 20,855.

Round 2: the forms `os.getenv('NAME')`, `process.env.NAME` and `ENV['NAME']` are read too (the reviewer's two and Ruby's);
all three are in the test's list for the hook, the classifier and the review scan.
