# The upload check's sentence, and the first low-risk lines in the ledger

`CONTRIBUTING.md` now says what `tests/push.py` does since its fix: it uploads exactly the commit it tested, only on
a pass, and a commit or an edit made in the checkout while the checks run stops it, so nothing is uploaded. The old
sentence said it "pushes only a pass", which was true of the result and silent about which commit went up.

The build ledger's list of low-risk findings kept for later has its first four lines, each read as low by its
reviewer and checked by the auditor against the owner's rule. One finding first thought low (the same saved
infrastructure plan used for production) was read as medium by the auditor and is fixed in this landing, so it is
not on the list.
