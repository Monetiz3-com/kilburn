### Fixed
- `factory fresh --look` no longer calls an answer "your answer" when the answers file did not hold the key: it says
  "not said: taken as not sure, so treated as yes" (or "no", for the new private repository). The first-day guide and
  the set-up skill have the chat ask the owner both questions (may a new private repository be made; does anything
  outside the repository make a merge go live) and write both keys.
- On a copy that holds only part of the history (a shallow clone) the look says so, and counts it as more than any
  number of commits, instead of "commits of history: 1".
- The look's line about files it did not read gives five names and a count, and says files that are not text (images)
  as a group ("N files that are not text were not read").
- The sentence about old instruction files nobody chose about (doctor, the start of an agent) gives five whole names and
  a count, and is no longer cut in the middle of a file name.
