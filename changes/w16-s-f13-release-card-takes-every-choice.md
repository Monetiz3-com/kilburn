# The release card command takes every choice the owner has, `restore` included

The command line kept its own list of five choices and lacked `restore`. It now reads the one list in `common`, so a
choice added there is never missing here. `tests/test_runner.py` parses `factory release-card 7 --choice <c>` for each
choice in that list; putting the old list back fails it on `restore`.
