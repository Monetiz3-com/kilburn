### Fixed
- For an npm, pnpm or yarn project the gate's name and test command follow the lock file (`pnpm test`, `yarn test`,
  else `npm test`), and a workspace whose root names no test tool takes its profile from its members (`ts-vitest`).
  Python test files the kit finds under folders that no gate running Python covers are said in one sentence, with the
  count and the folders, and "ask an engineer for the command".
