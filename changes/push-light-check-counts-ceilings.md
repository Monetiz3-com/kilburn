### Fixed
- `tests/push.py`: the check after a second merge also counts the size ceilings. Two pushes that each fitted landed
  together and left the branch head over the core's ceiling, which then refused every push.
