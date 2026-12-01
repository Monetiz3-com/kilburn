### Changed
- A run that died with the computer or the runner is no longer counted as a failed attempt. The runner writes a
  `Factory run ended` line on the card when an agent's run is over, whatever came out of it. The next pass gives back
  the attempt of a run that has no such line and says so on the card. A run that ended is never given back, only the
  runner's own account is read, and a card whose run is cut off three times in a row is counted from the third.
