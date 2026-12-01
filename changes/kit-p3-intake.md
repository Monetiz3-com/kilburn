### Added
- **Intake, profiles and skills** (FK-302, FK-301, FK-306): `mirror` turns a labelled issue #n into root task `n`
  and spec task `n.s`, parking `n.s` as needs-info until the card has a Goal and an Acceptance (an edit, or a reply
  from someone with write access); one model family is now the default, and `profile: cross-family` enforces two
  families with every spec reviewed; `skills/` holds the lead, build and review skills, using only real commands.

### Changed
- `require_two_families` defaults to `false` (FK-301); set `profile: cross-family` to keep the two-family route.
  Labelled issues now become root `n` (was `I<n>`); an older store's `I<n>` roots are left as they are.
