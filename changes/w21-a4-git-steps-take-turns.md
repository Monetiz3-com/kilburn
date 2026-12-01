### Fixed
- With more than one agent running, the cards' git steps no longer collide in the runner's one copy of the project. Two
  of them at once failed on git's own locks (`could not lock config file`, `bad object .../HEAD`) and a card lost its
  turn. The runner's git commands now take turns; an agent's own long run, in its own working copy, stays parallel.
