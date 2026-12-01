# A kept map with a file missing is not kept

A map kept with one of its files lost (the names, the edges, the index, the list of passes or the owner's text) was
still called kept: `map check` said all is well and `map build` said "already kept; nothing was done", while the plan
check, which needs those files, refused every plan with no remedy. A map is now kept only when every file it was made
with is there, so `map check` says there is none and `map build` makes it again (`tests/test_w22_map_kept.py`, through
the real commands, one file at a time; the test fails with the old check).
