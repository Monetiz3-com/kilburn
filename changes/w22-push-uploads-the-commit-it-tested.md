### Fixed
- `tests/push.py` uploads exactly the commit it tested. It records the merged commit the checks run on and, when they
  have passed, uploads that commit to the branch; if the checkout is on another commit, or has an edit, by then (something
  was committed or changed in it while the checks ran) nothing is uploaded and it says so: "the checkout changed while
  the checks ran: nothing was uploaded; run it again". Before this a commit made during a run was uploaded untested.
