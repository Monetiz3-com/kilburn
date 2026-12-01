# Ledger: a line that did not parse was pushed unrun

The build ledger records, under where the build broke its own rules, that a runner line with its colon inside a comment was
pushed without the fast set, and that the rule is now that only `tests/push.py` pushes.
