# A waiting infrastructure apply is not bypassed by a later version

### Fixed
- After an infrastructure change landed on the first yes and waited for the second, a later commit that touched no
  infrastructure was staged and offered for production at once, and the second yes pressed afterwards never applied the
  change. Staging now walks main back to the last applied infrastructure version, however far, and applies each version
  that changes infrastructure and is not applied, oldest first, or stops with that version's own words.
- An owner's yes on a plan after staging has failed twice counts as the retry of staging, so no separate press is
  needed. The page's landed rows no longer stop after twenty versions, and a revert that restores the infrastructure
  files of the last applied version drops the row and lets staging go on.
