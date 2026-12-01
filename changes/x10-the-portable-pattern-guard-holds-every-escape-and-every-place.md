### Fixed
- The test that holds every pattern the kit gives git as an extended expression to what a Mac reads now allows a
  backslash only before what means something in one (`. [ ] \ ( ) * + ? { } | ^ $`), so the escapes Python's `re.escape`
  writes before a hyphen, a space or a hash are refused too; it holds the pattern of the timed-job search, and the two
  `git config --get-regexp` patterns, and it says in its words that a pattern built from variables is held by a sample.
  The task id in the search of the log is escaped for a POSIX expression before it is searched for.
- The scan's check that its search found something at all catches only a search that found nothing in every file: the
  test of the patterns is the real defence against what happened on a Mac, where a search found nothing for one word and
  something for the others.
