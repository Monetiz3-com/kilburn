### Fixed
- The test of the page's agents sentence put its own tick in the runner's place and took the tick away afterwards,
  so every later test in the same process found none. It now puts the real tick back.
