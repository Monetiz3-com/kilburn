# The kept answer of the infrastructure walk is gone, and a superseded change is dropped

### Fixed
- The walk back to the last applied infrastructure version no longer keeps its answers in a file, where one file written
  by any process of the owner's user could hide a change that waited for its second yes. The version that ends the walk
  is confirmed by GitHub's own status each time, and a version without a plan of the factory's is remembered in memory
  for the life of the process only.
- A version whose every infrastructure file is changed again by a later version that waits is dropped, and the later
  version's row says "Change #N is superseded by this one: nothing to approve for it": a later commit that reverts a
  waiting change and carries an edit of its own no longer leaves the reverted change to be applied.
