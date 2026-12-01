### Fixed
- The release commit the kit's own tool writes (`factory ceilings --write`: every size ceiling restated in one line, at
  the next hundred above what its folder holds, with no history of raises) failed two of the kit's own ceiling tests,
  found when the fourth landing's release commit was first made. One test read the restated block as a silent raise of a
  package's first number; it is now skipped, in words, at a release commit, where a test of its own holds the block: no
  folder may be restated above the number that stood on the commit the release follows. The other test took the core's
  first number from what CONTRIBUTING.md said that day and would have failed on every commit after a release; it now
  sets that number itself.
- A new test makes the release commit for this kit in a throwaway repository that borrows the kit's objects and changes
  nothing in it, and runs both files of ceiling tests on that commit and on the commit after it once main has the
  release. Until now the tool and the tests had only been tried apart. Tests only: no ceiling and no code changes.
- A reviewer showed that the first form of this fix let a release wash a raise: the commit before a release could
  edit a package's ceiling upward in place and grow the package, and the release, held only to its parent's words,
  restated the new size and passed. At a release commit the first-number rule is no longer skipped: it is applied to
  the commit the release follows, and a test makes that pair of commits in a throwaway repository and holds that the
  release commit fails.
- Run at a release commit itself, the two tests that make a release in a throwaway repository start from the commit
  the release follows, so they make that same release again and do not stack one release on another.
- A commit placed on top of a release commit before main has the release fails the first-number rule, as before, and
  now says why and what to do: a release commit is the last commit of the branch a release lands from; the fix goes on
  the working branch and the release commit is made again. `docs/COMMANDS.md` says the same of `ceilings`, and a test
  holds the words.
