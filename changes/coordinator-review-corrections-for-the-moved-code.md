# Corrections after the review of the moved code

- `reach_evidence` is classed as one the core reads (a reviewer judges from it).
- The page's paragraph about the code never builds a map (`paragraph`); the build step set-up and adoption ask is
  `built`. "Not mapped" is said only when no reader, repository or commit is there; any other failure is said as a
  failure.
- The dependency reader now reads `[dependency-groups]`, `[build-system] requires`, uv's and PDM's dev lists and
  Poetry's dependency tables, and says "cannot be checked" for any other form that could name a package, so the package
  limit is never silent for them.
- The page's sentences are tied by a test to the values the core offers; a plan item that cannot be accepted no longer
  says "Accepting it" (it has a sentence of its own).
- The digest of the kit's code reads every folder of the code, not only the core, the code map and the readers; the
  tests that name the kit's folders find them instead of listing them.
