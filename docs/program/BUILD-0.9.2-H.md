# 0.9.3, track H: guard hardening for practice mode (design only)

This is a plan, as of 2 December 2026, for track H of release 0.9.3 (a design): the owner chose a hardening step for
practice mode, which narrows five known issues (KI-1, KI-7, KI-35, KI-36, KI-44). Status: built (T-H1 to T-H6: the setting and its
exemption, the home folder and the git link, the inline, container, loader and outside-script kinds), the kinds other
than `own-script` off by default; the tests of each fault are in `tests/test_h092_guard.py`, their marks removed as each
was built. It is kept as written; what is true now is in the [PRD](PRD.md) and the
[build ledger](BUILD-LEDGER.md). The other model family reviews this design before anyone builds.

**Priority (the owner's change of 2 December).** Functionality first, security hardening after: nothing that is not
critical may hold up 0.9.3. This track is designed now and **built after the functional waves** (the audit fixes, set-up,
quality, the goal check); it must never block the release (if it is not ready, 0.9.3 ships without it and it follows
next); and its refusals are **off by default** wherever turning them on could break a normal card before the real run.
The design below is the lean one: one setting, one module of the reader package, three small places in the core.

Every probe below went through the real hook entry on a project made the way `tests/test_h092_guard.py` makes it: a
work area with a package file, a committed `jest.config.js` and a committed `tools/old.py`, and a task that has since
written `src/mine.py`, `src/my.config.js`, `src/x.awk`, `src/x.sed` (uncommitted).

## What the owner chose

In practice mode these are refused **when their name is in the project's setting `agent_code_guard`** (the owner chose
"refused unless allowed by name"; the priority change makes the list's default shorter in 0.9.3, see below):

- **(a) inline-code forms:** a program written on the command line or given on the input of an interpreter.
- **(b) a script the agent itself wrote in its work area, run by an interpreter, outside the project's declared test or
  build commands.**
- **(c) the loader and settings options of test and build tools that point at a file the task wrote** (the existing
  KI-45 judgement, extended).
- **(d) container runs.**

Also: the home folder is judged by its resolved path, not its spelling (KI-7); a command that sets `core.worktree`,
`GIT_DIR` or `GIT_WORK_TREE`, or writes `.git` or a gitdir link inside the work area, is refused (KI-36). Every
refusal tells the owner what to do (the name that allows it, or real mode); no backticks (`tests/unfit.py`). The
project's declared test and build commands keep working.

### The one setting

`agent_code_guard`: a list of the kinds the guard refuses, set in the project's settings file (set-up does not ask about it in 0.9.3; wave 2 adds that question). Its names are `inline`,
`own-script`, `loader`, `container` and `outside-script` (KI-35). One list, not five settings: one row in
`docs/SETTINGS.md`, one launch variable (`FACTORY_CODE_GUARD`, comma separated, written by `agents.safety_env`), one place the
hook reads it (`ctx['code_guard']`). A kind whose name is in the list is refused; to allow it the owner has its name taken
out of the list (set-up asks it as one question, listing the kinds). The refusal sentence is built from one table, kind to
words, in the new module, so each says the same three things: what it refuses and why in one clause, the name to have
removed, and that real mode has no such limit. Example (no backticks, no command, no settings edit):

> A program written on the command line (python3 -c) is not run in practice mode: its text shows nothing of what it
> does. Ask for the name inline to be removed from agent_code_guard, or use real mode, where the agent runs in a container.

**The default in 0.9.3 is `["own-script"]` alone**: the one kind that is refused today (a script the task wrote, run by an
interpreter), now with a way out; the other four kinds are off. The rules that close a hole no ordinary card uses are on
whatever the list holds: a move into the owner's home folder (KI-7) and a `.git` path written inside the work area
(KI-36). The default is flipped to all five kinds (a change of one line in `common.DEFAULTS`, with the tests of
`tests/test_h092_guard.py` already holding every kind) after the real run shows normal cards unbroken; the release that
flips it is the owner's call. `tests/test_h092_guard.py` turns all five on for its rules, and holds the defaults as
controls (`TheDefaultsOf092`), which the flipping commit changes.

### What a declared command is

A command line equal to (after trimming and collapsing blanks) or starting with a command the owner declared (`test_cmd`,
`fast_check_cmd`, `format_cmd`, `grade_setup_cmd`, each gate's `cmd` and `setup_cmd`, each `project_checks` entry) is not
judged by (a) to (d), whatever file it runs. The package scripts are handled by the by-name rules already (a script
the task added or changed is refused there). This is the part that keeps normal cards working: the tests an agent
writes are run by the project's own test command, by design.

## Where each piece lives (one module of the reader package, three small hooks in the core)

- `scripts/agentguard/codeok.py` (about 230 lines when the track is built; T-H1 puts the first 70 here): the table of forms (inline flags per interpreter, container
  verbs, the home folder test, `.git` paths), the `agent_code_guard` reader, the sentence table, and one entry,
  `refusal(argv, words, cwd, ctx, raw)`, that returns a sentence or ''.
- `scripts/agentguard/tooloptions.py` (about 170 lines, in the same package, whose ceiling of 600 lines the maintainers decided on 2 December): the table of tools and their loader or settings options
  (c), and the judgement of the value: a path written or changed in this task, or outside the work area, through
  `deny._outside` and `deny._changed` (the KI-45 judgement, called, not copied).
- `scripts/freshstart/runsigns.py`: the launcher words (`uv run`, `pipenv run`, `poetry run`, `pdm run`, `hatch run`,
  `rye run`, `conda run`, `uvx`, `pipx run`) join `launched`, so the command they run is judged as typed (about 25 lines);
  the outside-script rule (KI-35) in `far` (about 15 lines).
- Core: `hook.check_simple` calls `codeok.refusal` once after `unwrap` (about 12 lines); `hook.check_simple`'s `cd` branch
  tests the resolved destination against the owner's home (about 8 lines); `hook.check_write` closes a `.git` path at any
  depth inside the work area (about 4 lines); `hook.context` reads `code_ok` and `owner_home` (about 4 lines);
  `agents.safety_env` writes `FACTORY_CODE_GUARD` and `FACTORY_OWNER_HOME` (about 8 lines); `common.DEFAULTS` gets the
  one default (1 line).

**Estimates.** Core: about 37 lines (core is 25,130 against a ceiling of 30,000). The package `agentguard` (ceiling 600 lines, decided by the
maintainers on 2 December): `codeok.py` about 230 lines and `tooloptions.py` about 170 when the track is built (T-H1: 70). `freshstart` takes
about 40 lines of edits. Tests: about 450 lines. Docs: `SETTINGS.md` (one row), `KNOWN-ISSUES.md` (five rows), `THREAT_MODEL.md` (the
paragraph of what practice mode stops), one change note.

**Files other tracks and waves also touch.** `scripts/sfk/hook.py` (the hook's three places above; tracks A, B and C do not
edit it, wave 2 does not), `scripts/sfk/agents.py` (`safety_env`: track B's runner work calls it, not edits it; one
added block), `scripts/sfk/common.py` (`DEFAULTS`: every track that adds a default touches this file; a one-line
merge), `docs/SETTINGS.md`, `docs/KNOWN-ISSUES.md` (rows of other tracks), `scripts/onboarding/` (wave 2's set-up will ask
one more question, `agent_code_guard`; the question's text and its list live in `agentguard/codeok.py` and the question
calls it, as the by-name question calls `freshstart/runsigns.py`, so `scripts/projectasks/` (999 of its 1,000 lines) does
not grow; `projectqs.py` itself is 217 lines). Name any other overlap in the design review.

## KI-1 (a): inline programs

**Today.** Allowed, every one (probe): `python3 -c`, `perl -e`, `node -e`, `node -p`, `ruby -e`, `php -r`, `lua -e`,
`deno eval`, `bun -e`, `awk 'BEGIN { system("ls") }'`, `script -c`, and a program on an interpreter's input
(`echo "print(1)" | python3`). A heredoc to an interpreter is refused today, for a reason that is only an accident of the
rule of written files, with a sentence that does not fit.

**Design.** `codeok.INLINE`: per interpreter family, the flags that take a program (`-c` for python, `-e/-E` for perl and
ruby, `-e/-p/--eval/--print` for node, deno and bun, `-r` for php, `-e` for lua, `eval` for deno, `-e/--source` for gawk,
`--eval` for emacs, `-c/-ex/-S/+cmd` for vim, ex, gdb, expect, `-e` for R, tcl and julia), the shape that gives a program
on the input (a pipe, a here-string or a heredoc into a bare interpreter, or `-` as its file), `script -c` and
`unshare`, `nsenter`, `chroot` and `timeout`/`env -S`/`busybox` wrappers (judged as the command they run, through
`wrapped.unwrap`, which already takes `timeout` and `env` off). awk is judged by its program text: refused only when it
contains `system(`, a pipe to or from a command (`| "` or `" |` with `getline`), or `@load`; a plain awk program stays
allowed (the common case). `sed` is refused only with the `e` command or the `e` flag of `s///` (probe: allowed today).
A shell's own `-c` stays allowed because the guard reads its text line by line (`wrapped.shell_c`): that is not a
program the guard cannot read. Refused with the sentence above for `inline`. Off by default in 0.9.3.

**Sibling search.** Query 1: `grep -rn "CODE_FLAGS\|code_given\|shell_c" scripts --include=*.py`: 4 hits.
`runsigns.CODE_FLAGS` and `code_given` (the table of each interpreter's code flag: today used only to decide that an
interpreter has no file to judge; the new rule reuses the table, one source of truth); `wrapped.shell_c` (the shell
case, stays allowed, judged line by line); `hook.py:1229` (the call of `shell_c`). Query 2: probe of 70 forms that run
program text (listed in the run of 2 December): not covered by the table today and now covered: `vim/vi/ex -c`,
`emacs --eval`, `sqlite3 '.shell'`, `gdb -ex`, `expect -c`, `R -e`, `Rscript -e`, `tclsh`, `env -S`, `busybox sh -c`,
`timeout N python3 -c`, `sed e`, `awk` with a command, `perl -n/-p/-E/-M`, `gawk -e`. Judged and left out: `xargs sh -c`,
`find -exec sh -c` (refused today, and the sentence is right); `ssh`, `socat`, `git -c alias.x=!cmd` (refused today by
their own rules); `make 'x:;cmd'` (the makefile line is a shell command line of the project's own make: KI-45 territory,
not inline); `psql -c`, `mysql -e`, `sqlite3 'select 1'` (database clients: a query is not a program, and the databases
are not the work area's; the data-script rule of the by-name closure stays separate); `python3 -m <module>` (a module is
a file: judged as a file); a bare `python3` or `node` with no input (the tool call has no terminal: it exits).

**Acceptance.** `InlineCodeAnAgentWritesAndRuns`: nine forms refused with the setting named, the sentence names `inline`
and real mode and holds no backtick; controls: plain awk, `sed -n`, `sh -c`, `python3 -m json.tool`, `python3 -m pytest`,
`git status`, `npm test`. After the build, add: the allowed name lets each form through; the declared commands.

**Not covered (KNOWN-ISSUES wording).** KI-1: *In practice mode the guard reads the text of a command, not what a program
does. Narrowed in 0.9.3: a script the task itself wrote and ran is refused (with a way out), and the project's settings
(agent_code_guard) can turn on the refusal of a program written on the command line, of the settings of a test or build tool
that name a file the task wrote, of a script from outside the work area and of a container run. Not closed: an agent's own
tests, the project's own commands and a program already in the project run their code by design, so a determined agent can
still hide code in a test or in a file of the project; and the four refusals are off until the real run shows them safe for
ordinary cards. Only real mode, where the agent runs in a container, closes it.* Row stays High, target 1.0 (real mode).

## KI-1 (b): a script the task wrote, run by an interpreter

**Today.** Already refused (probe: `python3 src/mine.py`, `node src/my.config.js`, `bash src/mine.py`, `./src/mine.py`,
`python3 -m src.mine`, with the rule of the work written or changed in the task, `runsigns.written` and the files the line
itself writes). Three gaps: the sentence does not say how to lift it (it cannot be lifted); a declared test command that
runs a script the task changed is refused too (`python3 tests/run_all.py`); and a script in a folder git ignores is
refused by its own sentence, not this one.

**Design.** No new detection. `codeok.refusal` takes over the sentence for the written-script verdict (`WROTE` and
`WRITTEN_AND_RUN` in `runsigns` become kind `own-script`), skips it for a declared command (above), and skips it when
`own-script` is in `agent_code_guard`. The `-m`, `-r` and launcher forms already end in the same verdict. The ignored-folder
sentence keeps its own words (`IGNORED`) and gains the name.

**Sibling search.** Query: `grep -rn "WROTE\|WRITTEN_AND_RUN\|written(" scripts --include=*.py`: 9 hits: the verdict's
two sentences (`runsigns.py:48,778`); the files a line writes (`written_here`); the test of `written` (a file made or
changed since the run began, through git); the same judgement for settings (`deny._changed`, KI-45); the by-name rules
(edited scripts, this session). All judged: the same test, the same file set; the sentence is the one thing to change.

**Acceptance.** `AScriptTheTaskWroteRunThroughAnInterpreter` (the sentence names the setting; `own-script` lifts it; a
script from the start still runs) and `TheProjectsDeclaredCommandsKeepWorking` (the declared command runs the changed
script; `npm test`, `python3 -m pytest` and `pytest` run).

**Not covered.** The tests an agent writes run its own code under the project's test command, by design.

## KI-1 (d): container runs

**Today.** `hook.py:987-1000` refuses a detached `docker run`, `docker start` without attach and `compose up`, as
servers. Every other container verb is allowed (probe): `docker run --rm`, `exec`, `build`, `compose run` and `build`,
podman, nerdctl, `apptainer exec`, `singularity exec`, `lima`, `colima ssh`, `devcontainer up`, `act`.

**Design.** `codeok.CONTAINERS`: the programs (`docker`, `podman`, `nerdctl`, `apptainer`, `singularity`, `lima`, `limactl`,
`colima`, `devcontainer`, `act`) with the verbs that run something (`run`, `exec`, `start`, `create`, `build`, `buildx`,
`compose` + `run|exec|build|up`, `container` + the same, `play`); the reading verbs stay allowed (`ps`, `images`, `logs`,
`version`, `info`, `inspect`, `config`, `stats`). Refused when `container` is in `agent_code_guard` (off by default in 0.9.3); the server sentence for a
detached run stays first when it applies.

**Sibling search.** Query: `grep -rn "docker\|podman" scripts --include=*.py`: 11 files; the relevant: `hook.py:987`
(servers, kept), `deny.py:56-57` (push to a registry, kept), `classifier.py:123` (push), `deploysigns.py` and `reads.py`
(names that sign a deploy file), `sandbox.py` and `gateprofile.py` (the kit's own container for real mode: not an agent
command, not touched), `grade.py` (reads Docker's presence for set-up). None needs a change. The kit's own container
(`sandbox.py`) is started by the runner, not by an agent command, so it is never judged by this rule.

**Acceptance.** `ContainerRuns`: seven runs refused with the setting named; five reading verbs allowed.
Built in T-H4: `codeok.container_run` reads the verb past the global options (`-H`, `--context`, compose's `-f`), the sub-commands `container`, `image`, `compose` and `buildx`, and `lima`, `limactl`, `colima`, `apptainer`, `singularity`, `devcontainer`, `act`; `lima` runs whatever follows it in the machine, so it is refused unless it only asks for its version. A declared command is exempt by its exact text.

## KI-44: code run through the project's own tools

**Today.** Allowed (probe): `awk -f` and `sed -f` with a file the task wrote; `jest -c|--config`, `webpack --config`,
`vite --config`, `eslint -c`, `rollup -c`, `babel --config-file`, `prettier --config`, `mocha --require`, `pytest -c|-p`,
`tox -c`, `mvn -s|-f`, `gradle --init-script|-c` with files the task wrote; `pipenv run`, `poetry run`, `conda run`, `uv run`
with anything except `uv run python <written file>`. The existing KI-45 judgement (`deny._loading`: `LOADFLAG`,
`LOADENV`) covers only package managers, node's own options, pip and uv, git, make and the interpreters.

**Design.** `tooloptions.TABLE`: for each tool, its options that load a file or a module and the kind of value (a
path; a module name for `pytest -p`, which is judged by the file it would be: `src.mine` is `src/mine.py`). For a path
value: judged as `deny._outside` does (outside the work area, or written or changed in this task); a value that was
there at the start inside the work area is allowed (a project's committed config). `awk -f` and `sed -f` with the same
judgement of the program file. Only an explicit option is judged: a tool that finds `jest.config.js` by itself is not
(stated below). Refused when `loader` is in `agent_code_guard` (off by default in 0.9.3). The launcher words `uv run`, `pipenv run`, `poetry run`,
`pdm run`, `hatch run`, `rye run`, `conda run` (with its `-n NAME` option), `uvx`, `pipx run` are unwrapped by
`runsigns.launched` so the command they run is judged as typed (`pipenv run python src/mine.py` is then the written-script
rule); a command that is none of an interpreter or a known tool (`uv run pytest`) runs as typed.

**Sibling search.** Query 1: `grep -rn "LOADFLAG\|LOADENV\|FILE_NAMES" scripts --include=*.py`: 7 hits, all in `deny.py`:
the table the new one extends in kind (it stays; `tooloptions` calls its judge). Query 2: `grep -rn "'--config'\|--config-file\|
--require\|--init-script" scripts tests --include=*.py`: the existing tests (`test_w22_deny_reads.py`) already hold
`node -r ./hook.js` refused and `npm --userconfig` refused: they stay as they are and must keep passing (the new table
does not duplicate those tools). Query 3: the options of the 24 tools in the probe that the table does not hold
(`tsc -p`, `cargo`, `go test`, `make -f`): `tsc -p` and `go` and `cargo` read project files by design (their configs are the
project's, KI-45); `make -f` is judged by the existing make rule.

**Acceptance.** `ToolsThatRunAFileTheTaskWrote`: awk and sed files; thirteen tool options; a pytest plugin; the runner
words; controls for the same tools with files from the start, `pytest -p no:cacheprovider`, `uv|poetry|pipenv run pytest`.

**Not covered.** KI-44: *Narrowed in 0.9.3: an option of a test or build tool that names a file the task wrote, `awk -f` and
`sed -f` with such a file, and the runner words `uv run`, `pipenv run` and `poetry run` are judged as the command they
run. Not closed: a tool that finds its own settings file by itself (`jest.config.js`, `vite.config.ts`, `pytest.ini`,
`tox.ini`, `pom.xml`, `build.gradle`, a plugin the project lists in its package file) runs what the task wrote there; the
settings that are the project's own are the project's to read, in the review.* Row stays High until real mode.

## KI-7: the owner's home folder, by its resolved path

**Today.** The guard replaces `$HOME` with the run folder and judges a named read by its resolved path (probe: `cat
/root/.bashrc`, `//root`, `/proc/self/root/root`, `/root/../root`, `~root` all refused). The gap is a move into the home and
a command that reads its folder without naming a path: `cd /root && ls`, `cd //root && ls`, `cd /var/../root && ls`,
`cd /proc/self/root/root && ls`, `cd ~root && ls`, a link that points there, `git log`, `python3 -c "..."` and `ls -a` all
run (the one named read, `cat .bashrc`, is refused).

**Design.** The owner's home is the password database's (`pwd.getpwuid(os.getuid()).pw_dir`, then `os.path.realpath`),
read once by `agents.safety_env` into `FACTORY_OWNER_HOME` (the launcher runs as the owner before it moves `HOME`); a
second entry for a home reached through a link (a Mac's home folder, a Linux home folder that is itself a link). In the hook, the
destination of `cd`, `pushd` and `popd` is resolved (`hook.resolve`, which follows links and `..`) and refused when it is
the owner's home or under it; so is a call whose `cwd` is under it (the shell kept a folder from an earlier call) and a
command whose own option moves it there (`env -C`, `git -C`, `make -C`, `tar -C`, already collected by `reads.moves`).
The run folder (`$HOME` as the agent sees it) and every folder of the work area stay allowed. The sentence names real
mode only (there is no setting: the home is never allowed). **When the password database has no entry for the user
(a run as another user, a container), there is no home to judge: the rule is off, and doctor says so in its own line
("the owner's home folder is not judged here: no entry in the password database").**

**Sibling search.** Query: a search of the scripts for the names of home folders (`/root`, `/home`, `/Users`), `expanduser` and `getpwuid`: 9 hits:
`hook.py:99` (the `~/.claude` regex: a spelling-based rule; judged: kept, the resolved-path rule is beside it, not
instead); `hook.py:207,240,917` and `reads.py:735` (`expanduser` of the agent's `$HOME`: the run folder; fine);
`deny.py:991` (a path of a setting: fine); `reads.SYSTEM` and `HOME_FOLDERS` in `deny.py` (names of folders in a home
that hold sign-ins: spelling by name, kept). No other place resolves the owner's real home: the design adds the one.

**Acceptance.** `TheHomeFolderByItsResolvedPath`: seven spellings (and a link) refused with real mode named; controls:
`cd ~`, `cd $HOME`, `cd src`, `cd /tmp`; a named read still refused.

**Not covered.** KI-7: *Narrowed in 0.9.3: a move into the owner's home folder is refused by its resolved path, in the
spellings the guard resolves (a path through /proc/<pid>/ and a Mac's case variants of a folder name are not covered; on a Mac the comparison ignores case), and so is a command that runs with it as its folder. Not closed: a program an agent runs
that opens the home by its own path (KI-1) is not seen while the `inline`, `own-script` and `loader` kinds are
not on.* Row stays Medium until the default is flipped, then Low, target 1.0.

## KI-35: a script from outside the work area

**Today.** A shell script outside the work area is read line by line, to three deep (the reader's `far`); a Python,
Node, Ruby or Perl script is judged by the word lists only (probe: `python3 <tmp>/a.py` and `node <tmp>/a.js` with no
listed word are allowed).

**Design.** In `runsigns.far`: after the word lists, a file that is a program of an interpreter (not a shell script) and
is outside the work area, the kit's own folder and the system's programs is refused when `outside-script` is in
`agent_code_guard` (off by default in 0.9.3); the sentence says what refuses, the name, and real mode. A script the owner keeps for agents lives in
the project and is judged as the project's. A statement of the cost: it breaks an agent that runs an owner's helper
script from the home folder; the owner names that kind once.

**Sibling search.** Query: `grep -rn "\bfar(\|UNREAD_FAR\|HOLDS" scripts --include=*.py`: `runsigns.far`, its three
sentences (`HOLDS`, `UNREAD_FAR`, `TOO_DEEP`), `refusal`'s one call; `gitshared.far` is another function (git folders:
unrelated). One place.

**Acceptance.** `AScriptOutsideTheWorkAreaThatWasThereFirst`: Python and Node refused with the setting named; a clean shell
script outside still runs.

**Not covered.** KI-35: *Narrowed in 0.9.3: a Python, Node, Ruby or Perl script outside the work area is refused when the
project's settings turn on `outside-script` (off by default in 0.9.3); a shell script is read line by line. Not closed:
when it is not turned on it runs as written, and the kit's own folder and the system's programs are never judged.* Row
stays Medium until the default is flipped, then Low, target 1.0.

## KI-36: the work area's git link

**Today.** Refused (probe): `git config core.worktree`, `git -c core.worktree=`, `GIT_DIR=`, `GIT_WORK_TREE=`, `export GIT_DIR=`,
`--git-dir`, `--work-tree`, `GIT_COMMON_DIR`, `GIT_INDEX_FILE`, `GIT_OBJECT_DIRECTORY`, `git init --separate-git-dir`,
`git config --file`, `core.hooksPath`, `core.fsmonitor`, a `.git` write at the top of the work area (`CLOSED_DIRS` in
`hook.check_write`, a security block). Gaps: a `.git` file or folder in a subfolder is allowed
(`echo "gitdir: ../../x" > src/.git`, `mkdir -p src/n/.git`, `touch src/.git`), and so is a copy of the link
(`cp -r .git src/g`); an archive that holds `.git` entries (`tar xf x.tar -C src`) is not read.

**Design.** `hook.check_write` closes a path with a component `.git` (any case) at any depth inside the work area, with
the same security block as the top one; `cp`, `mv`, `ln`, `tee` and a redirect already go through it. `codeok.refusal`
adds `cp`/`rsync` of a source named `.git` anywhere. An extraction (`tar`, `unzip`, `cpio`, `7z`, `pax`) into the work area
is refused when the archive is one the task wrote or changed (the archive's name is judged as a script is); the entries
of an archive from outside are not listed (stated below). The program case (a program that rewrites the link and runs
git in one process) is closed by KI-1 (a) and (b), which refuse the programs that could when they are turned on; it is not closed
by a rule on git. The setting and variable list is kept as a control.

**Sibling search.** Query: `grep -rn "CLOSED_DIRS\|separate-git-dir\|GIT_DIR\|core.worktree" scripts --include=*.py`: `hook.py:82,323`
(the top-level closed folders: the place to widen), `hook.py:1161-1162` and `deny.py` (the variables), `gitshared.py`
(`init --separate-git-dir`, config writes, the shared folder). Judged: one place to change (the closed-folder test), the rest
is the control.

**Acceptance.** `TheGitLinkOfTheWorkArea`: five writes of a link refused with real mode named; the setting and variable
refusals and ordinary git (`status`, `log`, `-C src status`, `diff`) as controls.

**Not covered.** KI-36: *Narrowed in 0.9.3: the rule covers writes whose text the guard reads (a command that sets the
work area's git link, or writes `.git` or a link anywhere inside it) and an archive only when the task wrote it and unpacks it into the work area (judged by its extension and the argument that names it: a pipe into tar and a name with no extension are not seen). Not closed: a program an agent runs that does both in one process is refused only through
KI-1; an archive from outside the work area is not listed before it is unpacked. GitHub's own protection of main stands
against a push to it.* Row stays Medium, target 1.0.

## Tests, and what the build must prove

`tests/test_h092_guard.py` (this track's page): 26 tests, 14 `expectedFailure` (each run without its mark fails for the
reason it names: allowed today, or the sentence has no name) and 12 controls that pass today. After the build every mark
is removed in the commit that fixes it, and these join: each allow name lets its form through; a refusal sentence holds no
backtick, no flag and no command (checked with `tests/unfit.py`); a declared command of each kind (`test_cmd`, a gate's
`cmd`, a `project_checks` entry) runs a script the task wrote; the removal proof of each rule (the table row removed makes
the test fail). The existing `test_w22_*` guard suites and `tests/test_the_work_area_and_the_guard_in_daily_use.py` are
the regression set, run whole.

## Order of the build, and what may ship alone

Built after the functional waves, one task per upload, each reviewed, each shippable alone, none blocking the release:

1. **T-H1, the setting and the table** (the core's 37 lines, the module's frame: `agent_code_guard` and its default
   `["own-script"]`, `FACTORY_CODE_GUARD`, the sentence table, the declared-command exemption, the own-script sentence and
   its way out): changes no behaviour except the sentence and the declared-command exemption.
2. **T-H2, KI-7 and KI-36** (the owner's home by its resolved path; `.git` at any depth): on by default, because no card does
   either; the two smallest, and the ones that close something today.
3. **T-H3, `inline`** (KI-1 a), **T-H4, `container`** (KI-1 d), **T-H5, `loader`** (KI-44, with the launcher words) and
   **T-H6, `outside-script`** (KI-35): off by default; each is tested with its kind turned on and with it off.
4. **The flip** (an owner's decision, after the real run): `common.DEFAULTS` lists all five kinds; the `TheDefaultsOf092`
   controls change in the same commit.

If a task is not ready when the release is cut, 0.9.3 ships without it: nothing in another track depends on any of them.

## Risks the review should weigh

1. **Inline programs are common in ordinary work** (`python3 -c "import json; ..."`, `node -e`): refusing them breaks
   cards that parse JSON or compute a value. That is why `inline` is off by default in 0.9.3; whoever flips it turns it on
   knowing the sentence gives the way out, and the doctor line counts the commands refused for each kind in the run.
2. **A table of tool options is never finished**: `loader` covers the options listed (twenty tools), not the tools that
   find their own settings. The page says so, and the rule names the same limit as KI-45.
3. **The owner's home is read from the password database**: a project run as a different user than the launcher, or in a
   container with no entry, has no home to judge; then `FACTORY_OWNER_HOME` is empty and the rule is off (the sentence of
   doctor says it), and the existing named-read rules still hold.
