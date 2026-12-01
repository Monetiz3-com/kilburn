A task runner is judged by every task a run would start: `turbo run build` with `dependsOn ["^deploy"]` is refused when a
package's `deploy` deploys, through `turbo.json` (`tasks` or `pipeline`, `^task`, `package#task`), `nx.json`
(`targetDefaults`) and each `project.json` (its targets and what they depend on). When the graph file is not read in full,
a run of any task is refused if a package has a deploying script, and the sentence says so. `lerna publish` is refused as a
release and `lerna bootstrap` is judged as an install. `mise run NAME`, `mise NAME` and `deno task NAME` are followed like
`make` and `just`, with what a task depends on.

Which commands run a package's scripts is now read from npm's own documentation and source: `npm uninstall`, `prune`,
`dedupe`, `audit fix` and an install of a named package run only the `dependencies` scripts; `npm link` runs `prepare`;
`npm restart` runs `restart` or `stop` and `start` with their hooks. `npm run build --ignore-scripts` and
`npm test --ignore-scripts` run with the hooks off, and `bun test` (bun's own runner) runs no package script. The page
`docs/INFRA.md` says what is judged, and that a dependency's own install script is not.
