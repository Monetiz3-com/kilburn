### Fixed
- A runner started afresh for each pass takes over a dead runner's claim: the time this computer first saw the claim's tip is kept in a small file in the git folder, so the silence is learnt across processes; a missing, unreadable, other-tip or future-dated file starts the watch from now.
