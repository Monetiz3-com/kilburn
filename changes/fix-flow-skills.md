### Added
- `skills/flow/`: sixteen one-page skills, one per job of the agreed flow (set-up, the four parts of planning, spec,
  spec check, spec approval, build, build check, review, learn) and four that every job reads (memory, small changes,
  evidence, talking to the owner). They carry the lessons of the first projects and of the published agent write-ups
  as instructions. `tests/test_flow_skills.py` holds their shape: sixty lines at most, the same six parts in the same
  order, the step each serves, and only `factory` commands that exist. Not yet read by the runner's prompts.
