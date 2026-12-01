A graph or task file of the wrong shape (`"tasks": 5`, `"dependsOn": 5`, a file nested 100,000 deep, `"commands": 5`) no
longer stops the look that an agent's environment is made from; it is counted as not read in full, so a run of that tool is
refused when a package deploys, and the sentence says so. nx is read in its three places (`project.json` with the short
form `command`, the `nx` section of a `package.json`, `targetDefaults`) and its object form of `dependsOn`; a default keyed by
an executor is counted as not read in full.

`^task` now means the task in the packages the package uses (read from its package file, transitively), so a run of one
package is no longer refused for a deploying `build` in a package it does not use; where that is not known the strict
reading stays. Each tool is judged by its own files, `mise tasks run NAME` is followed like `mise run`, the options before a
`deno task` name are skipped, and a command that starts no task (`nx graph`, `nx show`, `turbo prune`) runs with a graph
that was not read.
