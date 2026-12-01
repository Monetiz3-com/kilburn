### Changed
- The words an owner approves for an infrastructure change, and the hash the approval is bound to, now come from what a
  change cannot write. `infra_plan_cmd` writes the binary plan; the new `infra_show_cmd` (the tool's own reading of it,
  for example `tofu show -json`) runs behind the same wrapper and its output is what the reader reads; the hash is the
  SHA-256 of the binary. The kept folder holds `plan.bin` and `plan.json`, and the apply re-reads the hash of the
  binary before it applies. A plan or drift command with no show command, and a plan, show or cost command whose first
  word is a path in the repository, are refused in words.
