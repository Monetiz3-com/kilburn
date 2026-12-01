---
name: react-run-tests
description: Run the component tests of a React project once and read the result. Use when you build or check a change in a project with a package.json and React components.
---

# Run the tests of a React project

## When

You are building or checking a change in a project whose `package.json` lists `react` and a test runner (`jest` or `vitest`).

## Do

1. Install what the project needs once with `npm ci` (or `npm install` when there is no lock file).
2. Run the tests once, never in watch mode: `CI=true npm test -- --watchAll=false` for Jest or Create React App, or `npx vitest run` for Vitest.
3. To run one file while you work, add its path: `CI=true npm test -- --watchAll=false src/Button.test.jsx`; run all of them before you finish.
4. Read the end of the output. Jest prints `Tests: 12 passed, 12 total`; Vitest prints `Tests  12 passed (12)`. A failure shows the test name and the expected and received values.
5. Test what a person sees and does (text on the screen, a click), with the project's testing library, not the component's inner state.

## Never

- Run `npm test` without `CI=true` or `--watchAll=false`: it stays in watch mode and never ends.
- Use `--passWithNoTests`, or `.skip` and `.only` in a committed test: a run with no tests proves nothing.
- Change a test to make it pass.

## Done when

- The runner ends with all tests passed, and its output names the number of tests it ran.
