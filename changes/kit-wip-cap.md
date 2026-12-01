### Added
- WIP cap per builder (FK-510): `wip_cap` in the config, default 2. A builder with that many unlanded PRs (tasks in
  review) is refused a new card, with the PRs named; `factory order --to <builder>` names the card a builder takes
  next or says why none. `wip_cap: 0` means no cap.
