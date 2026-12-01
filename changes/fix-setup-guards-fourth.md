### Changed
- A set-up driven by answers that ends without sending says so: the settings are written and not sent, the project is
  not set up yet, and the exact commands that remove what was written.
- Settings deleted by hand while origin holds them are found through git's own default branch, then the branches origin
  has, so a project whose default branch is not `main` is refused too.
- A forged row of a killed run's list for a file the owner may own is acted on only when git agrees: a new file must be
  untracked and made after the run began, an old text must be the text at the commit the run started from.
- Practice mode's stop names the network when the scan could only report places it could not read, not deploy files.
- A stale gate file is deleted only when its time is still the one read.
