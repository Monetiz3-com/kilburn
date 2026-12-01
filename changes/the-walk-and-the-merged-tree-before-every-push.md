### Fixed
- The demo's walk of a new project stopped at the urgent fix: a spec that changes a file already on main must now
  carry a design part, and the walk's stand-in spec writer wrote none. It writes one.
- `tests/push.py`: after a second merge it takes a second look at the merged tree before the push is tried once
  more: the tests either side of the merge touched, the tests that hold the whole tree (documents, published words,
  ceilings, the walks) and every closing check (`tests/fast.py --only`). Two pushes that each passed had landed
  together and left the head of the branch failing, four times in two hours.
- `tests/test_new_walk.py`: the whole walk of a new project is in the fast set, so a rule that breaks it is seen
  before the push and not by the next person who runs the demo.
