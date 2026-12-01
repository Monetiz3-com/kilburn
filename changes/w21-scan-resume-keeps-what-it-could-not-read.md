### Fixed
- A whole-tree scan that was stopped and then resumed with `--resume` now still says which paths it could not read and
  which binary files it left out, also those met before the stop. Before, the state it kept for going on did not hold
  those two lists, so the resumed scan reported only what it met after the stop and looked cleaner than it was.
