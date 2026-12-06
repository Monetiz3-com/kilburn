### Fixed
- The guard's `own-script` kind no longer lets an option with a value hide the file a task wrote from `deno test`,
  `deno bench` or `deno install` (`deno test --filter x src/mine_test.ts`, `--reporter dot`, `--jobs 2`,
  `--coverage cov`, `deno install -n x src/mine.ts`): those three take every word that looks like a path, and `deno`
  passes over a word that is not a path instead of stopping at it. A folder given to `deno test` is still not judged.
