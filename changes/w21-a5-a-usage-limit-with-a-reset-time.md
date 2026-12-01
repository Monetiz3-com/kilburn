### Changed
- When a model tool reports its usage limit together with the time it resets, a card waits until that time, not for
  the retry minutes. The time is read from the seconds the tool prints after `limit reached|` or from a written time
  with its zone; a clock time with no zone (`5pm`) is not read, and a time that has passed or is further off than the
  wait deadline is cut to the retry minutes or to the deadline. The page already says when the factory tries again,
  in the owner's own clock.
