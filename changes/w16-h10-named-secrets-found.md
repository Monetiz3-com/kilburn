# The built-in secret scan finds a secret under a longer name, in an environment line, and under a bare "token"

`{"db_password": "..."}`, `DB_PASS=...`, `PGPASSWORD=...` and `{"token": "..."}` went through the built-in patterns: the
name had to start a word, and an unquoted value was never read. A secret's name may now end a longer name, the same
names are read in an environment, ini or yaml line, and two patterns that read the same text are one finding. Calls,
references (`${...}`, `<...>`), placeholders, empty and short values and capital-letter names stay clean. Removing the
longer-name prefix, the unquoted pattern or the `pass` or `token` names fails the new tests in `tests/test_leaks.py`.
