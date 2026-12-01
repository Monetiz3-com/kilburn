# Set-up reads what a check runs before it offers it

The pre-fill of the project's checks offered a command by the name of its tool, and the default was the whole offered
list, so the owner accepted what they could not see. A line is now offered only when what it runs is read:

- a package script is offered only when it has no `pre` or `post` script around it, and when what it names (another
  script, a make target) is followed through the same rule; a loop, a chain longer than four or a link that cannot be
  read is not offered;
- after the tool, and its check word where it has one, only the flags listed for that tool (quiet, verbose, fail fast)
  and paths that stay inside the project are accepted; any other flag or word is not offered;
- the tool is a bare name or comes from `node_modules/.bin`, never `./tool`, `../x/tool` or `/usr/bin/tool`;
- a make target is read from its one definition: a target defined twice, a `::` rule or an `include` in the makefile
  means its targets are not offered.

What was found and not offered is still counted in the one sentence, and the owner can still type any command.

One tool is named by a path on purpose: `./gradlew` and `./mvnw` at the project's root, the ordinary check lines of a
JVM project. They are offered only when the file is a regular file (not a link) that git tracks, and then under the same
check word and no-extra-word rule as `gradle` and `mvn`; an untracked one, a link, one in a sub-folder or one followed by
another flag is not offered.

What a line cannot show is read too. Make reads the first of `GNUmakefile`, `makefile` and `Makefile`, so when more than
one exists no make target is offered. A makefile is trusted only when it holds nothing but comments, blank lines,
`.PHONY` lines, target lines and tab-indented recipe lines (no assignment, `export`, `include`, `define`, special target
or `$(shell`). `tox` and `nox` run their own config and are not offered. A `script-shell` setting in `.npmrc`,
`.yarnrc` or `.yarnrc.yml` keeps every package script from being offered. A path argument is resolved: one that is, or
passes through, a link out of the project is not offered. The question calls `./gradlew` and `./mvnw` "your project's
own wrapper".

A package file that is not what it should be (it does not parse, is not an object, or its scripts are a list, a string
or a number) is counted in the one sentence and never raises. A `script_shell` or `node-options` setting (any spelling)
in the project's npm or yarn settings file, or a `.env` that sets `NODE_OPTIONS`, keeps every package script from being
offered. A makefile that is a link out of the project is not read and is counted. The settings page now says that the
owner's own settings file in their home folder is read by the owner's own run of the tests, not by the gate.

A package file nested without end (so deep that reading it raises a recursion error, or runs out of memory) is counted
like any other file that does not parse. An `onload-script` setting is read like `node-options`: it keeps every package
script from being offered. A project npm or yarn settings file, or `.env`, that is a link out of the project is not
read and counts as a setting, as a makefile that is such a link does.
