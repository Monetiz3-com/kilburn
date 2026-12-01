### Added
- Checks by the building side. Two check-only roles on the secondary side, `spec_checker` and `build_checker`, sign in
  as the reviewer account and read exactly one version. A check is a real review whose first line is
  `Factory check: <role>`; a planning-side review starts `Factory review: <role>` (any review without a marker counts
  as the planning side's, as before). One function, `flow.latest_marked`, reads the latest review per version,
  account and kind for both the runner and the merge job, so a later review never erases an earlier check.
- A plain build needs an approved check and reaches the owner without a planning-side run. A risky build also needs
  the planning side's review: two reviewer accounts where two are set; with one, its approved check and its approved
  review on the same version from roles on different model families. With one account and one family a risky card
  is refused in plain words. A spec is checked first and then approved by the planning side; a check is not an
  approval of a spec. A new commit voids a check. The merge job applies the same rule, read from main.
- `factory doctor` says which rule is in force for risky cards. A checker or reviewer can never push.

### Fixed
- The marker is bound to the role that runs: the hook lets a checker or reviewer submit a review only with its own
  first line (`Factory check: <role>` for `spec_checker` and `build_checker`, `Factory review: <role>` for the
  reviewer roles), so a checker cannot pass as the planning side or the other way round. A body that is missing, comes
  from a file, or carries another role's marker is refused (rule `review-marker`).
- A plain build needs an approved check: a planning-side approval alone does not land it. A review with no marker
  counts as nothing for these rules, except as an owner's approval (an owner is a person).
- On the spec side the checker runs first on every spec; a check is not an approval of a spec.
