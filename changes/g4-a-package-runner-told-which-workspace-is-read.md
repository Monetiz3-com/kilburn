`pnpm --filter x run ship`, `yarn workspace x ship`, `npm run -w x ship`, `pnpm -C dir ship`, `yarn --cwd dir ship`, `npm
--prefix dir run ship` and `bun --filter x ship` ran a deploying script by its usual workspace spelling, because the look
took the first word after the runner for the script and the options that take a value were not skipped. The runner's
words are now read (the options that take a value, the workspace forms of npm, pnpm, yarn and bun, `--`), and a runner told
which workspace to use is judged by that workspace's own scripts (looked up by its name in its package file, or by its
folder), so a deploying script is refused in every spelling and an ordinary script of another workspace still runs. When the
workspace cannot be found, or is named by a pattern, or an option the reader does not know may take a value, the script is
refused by its name alone: never let through because it was not found. A script that runs another through a runner with a
workspace option is followed too.

A script name is now judged with the package it belongs to. `pnpm build` in a package whose `build` only compiles runs, though
another package's `build` deploys; in the package that deploys (or in a folder below it) it is refused; `pnpm -r build`, a
`--filter` pattern, a workspace nobody can find and `yarn workspaces foreach` are refused when any package's script of that
name deploys, and the sentence names which package ("the package script packages/pub:build holds a release command"). A
command run where no package file is at or above it is judged by the script's name alone. A script that sits in an old way of
working the owner hid is refused with the reason that it is hidden (the project's own checks run it in the full copy), not
with a release word.
