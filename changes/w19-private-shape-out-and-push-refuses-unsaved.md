### Changed
- `docs/program/BUILD-W19.md`: the parts on the large private project say what the kit did and no longer describe
  the project's shape; the ruling on a plan path the task creates is recorded (the deepest folder that exists is
  named; a new folder named like one beside it is refused unless listed).
- `tests/push.py` refuses a tree with changes that are not committed: the tests would see them and the push would
  not carry them. Found in review.
