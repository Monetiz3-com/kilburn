# A folder is part of a build only when a build above says so

One rule for every tool, the same one or another: what makes a folder part of a build is that the build lists it. A folder
that a build above lists as a module (Maven `<module>`, Gradle `include`, sbt sub-projects, and now the workspaces of npm,
yarn and pnpm) is never a gate. A folder with a build file of its own that a build above that does list modules leaves out is
a gate of its own, of the same tool or not (a root pom listing `a`, and `tools/gen/pom.xml` that nothing lists, are two gates:
the root's command never builds the second, so its tests never ran while its files sat under the root gate's paths). Under a
plain build that lists no modules, a nested build of the same tool cannot be told apart from part of it: the one gate stays and
set-up says, in one sentence, which folders have a build the root does not list, that the root's test command may not run
their tests, and how to guard one (a gate of its own, its folder in `paths`). That sentence is the eleventh of the census of
sentences that name a setting, and a test follows it. Tests: the root pom with an unlisted `tools/gen`, an npm root with
workspaces and an unlisted `tools/x`, the plain root with `docs/package.json`, and the interview saying it.
