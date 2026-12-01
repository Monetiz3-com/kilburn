### Changed
- `THREAT_MODEL.md`: the Python judge is said only as far as the code holds it (main's acceptance tests from a copy
  outside the change's tree, main's settings, an allow-listed environment, the interpreter's isolated mode, a path into
  the change's tree refused); the claim that no file of the change is loaded by the runner is taken out, since code of
  the change that runs earlier in the same job can still reach the judge's interpreter.
