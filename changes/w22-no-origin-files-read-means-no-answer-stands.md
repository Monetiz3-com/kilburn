### Fixed
- When the origin's own files were not read (no branch of it could be found, or its address is not the confirmed one), the
  scan says so as a read that failed: a typed "no" is not believed over the checkout's files, and it is not recorded. A
  project with no origin at all still reads its checkout.
- A "no" is not recorded while the fetch or the question to the origin failed ("I could not reach the origin, so I do
  not record your answer for files I did not see: try again when the network is back"); reading later with an old fetch
  is as before.
- The note on the address that was never confirmed is part of the version of the typed answer, as it always was; the
  comment on the list of left-out entries now says so.
