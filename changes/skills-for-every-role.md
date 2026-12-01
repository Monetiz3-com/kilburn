### Added
- Every role now reads its flow skills. The prompt of each role carries them (`agents.skills`), read from main as the
  lessons are, never from the working tree or a branch; a project whose main has no copy gets the kit's own. The
  prompt says that where a skill differs from the finishing rules, the finishing rules win. `ROLE_SKILLS` ties each
  role to its skills and `CHAT_SKILLS` names the ones for the conversations with the owner. `skill_gaps` reports a role
  with no skill, a named skill with no file, and a skill that no role and no chat reads; a test fails on any of them.

### Changed
- The sixteen skills under `skills/flow/` match what was built: checks and reviews are real reviews with their first
  line, waits are not attempts, the ladder and its three choices, retired acceptance cases, approvals as records for an
  exact version, `factory plan check`, `factory queue`, `factory page`, `factory learn` and `factory install`, and
  lessons that land only as a pull request of kind lessons with the owner's approval.
