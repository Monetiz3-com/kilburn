### Fixed
- A test server whose start command could not even begin left its log file open; it is now closed before the
  failure is passed on. The first run of the Windows job showed it on Python 3.9. The Windows test of the shell beside
  git compares the two paths as one file, since Windows may name the temporary folder by its short form.
