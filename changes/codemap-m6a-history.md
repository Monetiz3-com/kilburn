### Added
- The code reader reads history: the files that change together (a pair seen at least five times and in a third of the
  rarer file's commits, never from a commit touching more than forty files), the files that change most weighed by their
  size, and the files too large to read in one go (over 1,500 lines), on the map, in each area and on `map show`.
  Every window is anchored to the mapped commit's own date, not the clock; what is read of each commit is kept, so a
  rebuild asks git only for the new commits; a shallow copy is named as incomplete; git gets a time ceiling and the pair
  count a memory ceiling, and past either the map says history was skipped or cut.
