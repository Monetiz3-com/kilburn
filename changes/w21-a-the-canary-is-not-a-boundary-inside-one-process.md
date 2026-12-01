# The canary is not a boundary inside one process, and the forgery is held as an open test

The kit's own failing test, run with an acceptance test by a tool that shares its process, stops a change that
swallows every failure, not one that forges the tool's report: a product that lists the folder, prints the line that
says the kit's test failed and swallows the rest is believed. `THREAT_MODEL.md` says so in plain words, and
`tests/test_w21_canary.py` holds the forgery as an expected failure that passes the day it is refused. A report written
to a file outside the tree and a count of the tests run are what would narrow it, per tool.

The canary's name is now random letters with no fixed prefix, its body can vary the numbers it asserts (a profile's
test text may use `{a}` and `{b}`), and a profile's `canary.exit` names the status a run with one failing test ends
with: a run that ended with another status, or was killed, is read as one the runner did not judge. This does not close
the forgery, and the words say so.
