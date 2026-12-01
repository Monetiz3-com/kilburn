### Fixed
- The test that the origin's default branch is asked once for a folder in a careful place no longer fails when a minute
  ends between its two reads: the answer is kept for the minute it was asked in, and the test holds the clock.
