### Fixed
- The cost line of a wave's report added up every agent run of the project. It now counts the runs of the wave's own
  cards by role (a card belongs to the wave its `Wave task:` line names, a card that took another card's place
  included), and shows beside them `project` (every run) and `other_cards` (the runs of cards that are in no wave, such
  as plan cards). The hours of a card are no longer negative when its landing is dated before its opening: they are left
  out.
- The report no longer says only `wave 1 is closed`, which a reader takes as "the goal was met". It prints
  `tasks: closed (1 landed, 1 dropped)`, `goal: not checked by the kit`, and `measure: none set` (or the measure with
  `target not judged by the kit`); the page's line for the wave says the same.

### Changed
- The code that reads a wave's measure, the wave of each card and the cost of the runs moved from `reporting` to
  `planning` (`wavefacts.py`), line for line the same, so the report's package stays under its ceiling.
