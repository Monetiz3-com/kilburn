### Fixed
- `factory release-card --choice simpler` records the choice and leaves the card in a named wait, "simpler version
  requested": nothing runs, no attempt is used and no counter is reset until the task is cut smaller. It can still be
  dropped. `--choice more` adds `max_failures` from the config (once per card); `--more N` is gone.
- A card parked because a wait passed its deadline says what it waited for and for how long and offers only `retry`
  (the card runs again, no counter changes) and `drop`; `more` and `simpler` are refused for it. One release path
  serves both kinds of park, and the "offered" mark is cleared whenever a card leaves a park, so a later park posts
  its comment again.
- `other_family` is checked when the config loads.
