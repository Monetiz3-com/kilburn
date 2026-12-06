### Added
- A setting, `plain_builds_checked_by_other_family` (off by default, as before), makes the other model family check a
  plain build, not only a risky one: the check by the building side, under the reviewer account, was the only look at a
  plain build, by the family that built it. On, the other family does that check, at the cost of one more model run on
  its subscription for each plain build. A risky build and the checks of specs are unchanged (setting `jobs.checker.side`
  to the planning side did it too, but it moved the checks of specs and put a risky build's check and review on one
  side, which then needed a second reviewer account).
