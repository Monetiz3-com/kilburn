When a package script is looked up, the `pre` and `post` scripts of the same package are looked up too (npm and yarn run them
by themselves, and pnpm does by its setting: they are treated as run), so `npm test` with a `pretest` that deploys is
refused, in every spelling and every workspace form, and the sentence names the package and the hook.

Install-like commands (`npm install|i|ci|pack|version`, `pnpm install`, `yarn`, `bun install` and their workspace forms) are
judged by the lifecycle scripts they run (`preinstall`, `install`, `postinstall`, `prepare`, and for `pack` and `version` their
own hooks): when one holds a release command the command is refused with a sentence that names the package and the hook and
says the way out, `--ignore-scripts`, which is then allowed; a project whose lifecycle scripts are ordinary installs as
before. Told no workspace, an install is judged by every package, or by the one it runs in below the root.

`turbo run`, `nx run`, `nx run-many`, `nx affected`, `nx <task> <project>` and `lerna run` (also through `npx` or `dlx`) are read
for the task and the package they name and judged as scripts of that package, or of every package when none is named;
`npm exec -w x -- npm run build` runs its command in that workspace's folder; `bun run --filter "*" build` tries every
package; `cd -P dir` goes to `dir`. `pnpm -r --filter x build` and `npm run -w packages/x build` now run the one package
named. Still refused, because the dependency order cannot be told: `pnpm --filter x... build`.

The reading of package runners is its own module (`freshstart.runners`); the look's names carry the package files it read.
