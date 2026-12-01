### Changed
- The code reader after the study on a large project: the areas of a big project are a tree (a few dozen top-level parts, each
  opening into its areas) instead of a flat list with a cap that dropped the size split; code, documents and data are counted
  apart and the first sentence of `map show` counts code; a file that is a byte-for-byte copy of another is counted once; lock
  files and files whose header says they are generated (in any case) are not source; `./x.js` finds `x.ts` and every import on a
  line is read; a file in a test folder is a test only when it is named or written as one (otherwise the map says it cannot tell,
  never "tested"); the parser's own warnings about a project's files are not shown; building a commit that is already kept does
  nothing unless asked; and the map's folder ignores itself.
