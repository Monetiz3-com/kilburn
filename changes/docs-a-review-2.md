### Changed
- README, `docs/HOW-IT-WORKS.md` and the Master PRD after the second review: real mode needs each model provider's API
  key, held by the credential relay (practice mode needs none); the checks machine, not the runner, opens the next
  cards; the runner proposes lessons; the owner approves a spec only when the risk table names the owner; the claim
  that every message says what happened, what it means and what to do is narrowed to what tests hold; the README's
  comparison keeps the kit's own column and links the full table; "the machine" is split into the runner and the
  checks machine; the landing account is not the `lander` setting.
- `docs/flow-proof.json` step 4 says who reviews a spec as the code does; `docs/FLOW.md` written from it.
- Hidden checks: run by a cloud checks machine from the folder set-up names (`hidden_checks_dir`), filled by `factory hidden sync`; none when the checks run on the owner's computer.
