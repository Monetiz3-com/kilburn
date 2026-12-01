### Changed
- The count T31 owed. `scripts/` (the kit's modules and `factory.py`): 19,374 lines in 57 modules before T31, 16,680 in
  50 after it (the figures at the end of that task, before the later waves added code). What went, and why, is in
  `w8-t31-one-engine.md`.
- Two modules are imported by no other module and are reached by their file: `ci_base.py` is written into a project by
  `factory init` and run by that project's CI; `relay_client.py` is mounted into the agent's container by the
  sandbox. A test names them and proves each is reached, and fails for any module nothing reaches.
