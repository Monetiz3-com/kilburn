# A reverted infrastructure change is not applied, and the walk reads GitHub once

### Fixed
- A change that landed, was reverted and landed again was offered twice and the reverted one was applied before the
  last. The walk back to the last applied infrastructure version now ends at the newest version whose files are those of
  the last applied one, so what a revert undid is dropped.
- The walk read the statuses and the pull request comments of every unapplied infrastructure version on every staging
  attempt and every build of the page. Whether a version is applied, or never had a plan of the factory's, cannot change:
  it is asked of GitHub once and kept in a file of the apply folder.
