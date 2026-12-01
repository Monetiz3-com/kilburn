The guard no longer lets an agent run what the project's own `.factory/` folder holds, or a script of the owner's
checkout above its work area; a script that calls `git push` or `gh pr merge` (a command given as a string or as a list
of words) is listed by what it does, wherever its name sits; and a runner that discovers files (`unittest discover -s
DIR`, `pytest DIR`, `python -m pytest`, a shell pattern given to an interpreter) is judged by every file it takes in
under the folder. The reader of what an interpreter runs skips the options that take a value (`node --import tsx f.ts`
runs `f.ts`, no longer a file called `tsx`) for node, python, ruby, php, perl, the shells, tsx, ts-node, deno and bun, so
the sentence "an agent does not run a script it wrote or changed" is said only of the file that was. While files are
hidden, `git diff HEAD`, `--cached`, `git log -p` and `git show` run when their pathspecs leave every hidden file out or
the commits they read touch none, and the refusal prints the exact command to run instead, with one exclusion for each
hidden file or for each folder of which every tracked file is hidden. A card that is done has its work areas removed.
The docs say where the work areas are, how many a card makes and when each goes.

A package script is run by name (`npm run X`, `yarn X`, `pnpm X`, `bun run X`, `npm test`) only when the project's
checks call it (`test_cmd`, `fast_check_cmd`, `format_cmd`, each gate's `cmd` and `setup_cmd`, `grade_setup_cmd`, and
what those scripts call in turn), when the task's plan names it (`scripts` in the task's manifest, read from main) or
when the owner lists it in the new setting `agent_scripts_ok`, which is a setting that lowers a guard when added to and
which does not lift a script that holds a release command. Every other script, such as a database migration or a
provisioning script, is refused by name with a sentence that says the script is not one of the project's checks and
gives the way out; doctor says in one line how many package scripts an agent runs by name and how many not.

Every command, not only those the guard knows as readers, is judged by its path words (the word, what follows `=`, `@`
and `file://`): `install`, `dd if=`, `jq`, `curl file://`, `bash FILE`, `git add` and the rest are refused for a path
that names the checkout above the work area, another work area, the owner's records or a hidden file, and a refused read
of that kind stops that one call and no longer halts the team. A git command that changes the owner's shared git folder
(`branch -m/-D`, `remote add/set-url/remove`, `config` of `remote.*`, `branch.*`, `core.*`, `url.*`, `credential.*` and
`http.*`, `symbolic-ref` with a value, `reflog expire`, `gc --prune`, `tag -d`, `worktree add/remove/move/prune`) is
refused; reads and the agent's own branch stay. `git show REV:path`, `git log -p -- path`, `git blame path` and
`git diff REV -- path` run when the paths named are plainly not hidden, and the sentence for a refused form says it can
show hidden files and asks for the paths. A review posted by a run whose guard was not seen to run is withdrawn on
GitHub (the runner's own dismissal); when GitHub refuses, a line on the pull request tells the merge job not to count it
and the park says the approval must not be relied on; the owner's one choice is to run the review again.

The guard answers before the tool's own limit for a hook does, since a hook that passes that limit is not taken as a
refusal: a command longer than 20,000 characters (a path or a pattern longer than 4,096) is refused before any parsing,
a timer started at the guard's entry refuses the call by itself after 20 seconds (an alarm signal, or a watchdog thread
where there is none), and the settings written for the first model tool now state the hook's limit, 30 seconds, as the
second tool's already did at 60. A git command that makes a branch or tag whose name begins with a remote's (`origin/main`), or that
writes under `refs/remotes`, is refused, because git reads such a local name before the remote's own.

An agent's review counts for landing only once the runner has judged the run that made it: after each reviewing run the
runner writes a line on the pull request ("Factory: guarded review <id> by <account> on <head>") and the merge job
counts an agent account's review only when such a line, written by the runner's account or the merge job's own account (no other, an owner's comment included), names it.
No line (the minutes before the runner judged, a runner that stopped, a run with no record of the guard's decisions
outside a container) means the review does not count; a run not judged guarded has its reviews dismissed and its card
parks with one choice, run the review again. `dismiss_reviews` refuses an empty account name. A program's own script
in a word (`awk '{print $1}'`, `jq`, `sed -n '/a/p'`, `perl -e`) is no name, pattern or variable to the guard, a slash
word that is no path outside the work area is no read, and a runner that discovers files (`pytest`, `unittest
discover`) is refused only for files under `.factory/` and the checkout above the work area, so a project's own tests
run whatever words their strings hold.

A card that waits for the merge job on a review with no such line (the runner stopped between the review and its
judgment, and no run is going on) is said to wait, with its one choice, run this review again; the review is dismissed
first, and the choice is refused while it still stands.

A list from `ls`, `find` or `git ls-files`, in a substitution or backticks, as the list of a `for` loop, or piped into
`xargs`, is judged as a broad read of the tree (a credential file among the files refuses it, with the way out, and no
one is halted); any other word built when the line runs is refused for that one call. `NAME=$(mktemp -d)` and
`NAME=/a/plain/path` in the same line are paths in the temp folder or as written. A script run from outside the work
area is read and judged as one inside is, or refused if it cannot be read; a script written and run in one line is
refused. `git cat-file` runs only as `--batch-check`.

Where the owner's typed answer, that nothing here reaches a cloud or a server, stands for the files as they are, the
runner writes its guarded-review line for a run whose hook was not seen with the words "by the owner's record"; the
merge job counts that line only while the same record stands and no file the pull request changes is named like a
deploy file. A script that starts to deploy within the same pull request is caught only after it lands.

The review's status says how many reviews counted on the owner's record alone. When the record no longer covers a pull
request (it changes a file named like a deploy file, or the answer no longer stands for the files), the run is parked at
once, or the waiting card is, with a sentence that says why and what the owner does: run the review where the guard can
be seen to run, or review it themselves.

An agent account's review that has no line is kept in its place as dismissed, not dropped, so the account's older
approval does not come back over it; a request for changes stands whether or not it has a line. A line counts only
from a comment that was not edited. A review or a comment of a deleted account counts as nothing and stops nothing.
`GitHub.dismiss_reviews` asks only for the approvals and change requests that stand, and only for the named account (it
had asked for every review of the account, which GitHub refuses for a comment or a dismissed one, and raised on any
other account's review). In a pool of two the runner acts as the reviewing account: set-up's question and doctor's line
say that the check of a review's run rests on the guard alone.

A brace sequence of numbers or letters (`{1..3}`, `{a..e}`) is plain text, spelled out and judged name by name (one that
builds a credential file's name still halts). A loop variable whose list is plain words in the same line is judged with
those words in its place; a loop over a lister is the broad read, and any other built word is refused for that call.
A brace group with `..` that is not plain numbers or letters (`{-..0}env`) is left as written and refused.

The record route is taken only where the role's tool has no wired pre-tool hook and there is no container, and never for
a run the canary parked (a silent hook is a failed guard, not a missing one). The record covers a pull request only when
no changed file is named like a deploy file, is a workflow or a file that names the scripts a build runs, or holds a sign
of a deploy that main's own scan did not already hold, and every changed file can be listed and read as text; main is
fetched before the record is read.

The guard's lexer splits a `)` glued to `;`, `&&`, `||`, `|`, `&` (and the other glued punctuation) into its own tokens,
so the command after a substitution or a subshell is judged as a command, not as the first one's arguments. A shell's
`-e` is errexit, not code (its code option is `-c`; perl and ruby keep `-e`), so `bash -e s.sh` is judged as `bash s.sh`;
ksh, mksh, ash, fish, csh and tcsh are shells too. A name the line gives a plain value once, at the top of the line, stands
for it from that command on (`x=src; ls "$x"`; `tmp=$(mktemp -d)` for a path in the temp folder, which `..` cannot
leave, and `TMPDIR=` cannot move out of it); a name given a value twice, in a group or a subshell, or used before it is
given one, stays a word built at run time. `$PWD`, `$(pwd)` and `$(git rev-parse --show-toplevel)` are the work area,
`$HOME/` is the run's own home, `$((1+1))` is a number, a loop over words or a pattern is judged with them in its place,
and `xargs python3 -m tool` runs. A shell script from outside the work area is judged line by line as a typed line, and
followed three deep; a program file of an interpreter is judged by the word lists only. `git cat-file -t` and `-s` run.

A reader whose file names come from somewhere the line does not spell out is not allowed unjudged: `xargs cat < <(ls -a)`
and `xargs -a <(find .) cat` are the broad read of the tree (a credential file among the files refuses it, with the way
out); `xargs cat < list.txt`, `xargs -a list.txt wc -l` and `xargs --arg-file=list.txt head` are refused for that one
call, with the way out (name the files, or list them with a command that names them), whether or not the tree holds a
credential file. A feed of `/dev/null`, a program that reads no content (`echo`) and a lister piped in still run.

A package script an agent does not run by name is not run by the path of the file it runs either (`node --import tsx
apps/api/cli/provision.ts`, `tsx file`, `npx tsx file`, `python -m mod`): the file is refused with the script's name. A
file left out of the work area (a hidden one) is not run by an interpreter, as it is not read. `TMPDIR=` moves where
`mktemp` makes its folder only inside the temp folder, spelt either way (a Mac's `/tmp` is `/private/tmp`), and is a write
judged as one, so the owner's checkout is no place for it even when it sits under the temp folder. A shell script from
outside the work area also passes the classifier's rules, with a word split by a backslash and a newline joined first.
A python or node script from outside is judged only by the word lists. The owner's record also does not cover a pull
request that changes a file a held sign file names in its text (a script a deploy script sources); `Pulumi*.yaml`,
`sam.yaml` and `template.yaml` are deploy names. The coverage is made once for each (main's tip, head).

An agent runs by name the package scripts the project's checks call, the steps of a workflow that runs on pull requests,
the plan's, and the plain `lint`, `typecheck`, `format:check`, `test*` and `build` scripts, each only while its text and
what it calls hold no release word; `agent_scripts_no` (new setting) strikes one, and `agent_scripts_ok` lets one more in.
Set-up asks one question that lists them, and what the owner strikes is written to `agent_scripts_no`; doctor says how many
run and names the first five that do not. Set-up's finder of the project's checks offers only a single plain tool (a
script such as `vitest run && npm run typecheck` is not one), so it found none in a project whose scripts are plain
chains; the guard's closure is a different, looser rule, because it only decides what an agent may run, never what must
stay green. The launch environment reads the package files once for both lists.

A scoped package (`npx @angular/cli new x`, `bunx @scope/tool`) is a package's name, not a path to a script the agent
wrote: it is let through unless a file by that name is really there. A script run after a `cd` is judged from the folder
the `cd` moved to (tested for the written-and-run and the release-word cases).

The program file of a package script an agent does not run by name, and a hidden file, are not run by another road
either: through a package manager's launcher (`pnpm exec tsx f`, `pnpm dlx`, `yarn tsx f`, `yarn node --import tsx f`,
`yarn workspace P tsx f`, `npm exec -w P -- tsx f`, `npm --prefix P exec`, `pnpm --filter P exec`, `bunx`, `npx`), through
a pipe (`cat f | tsx` is `tsx < f`), as a module an option loads (`node -r ./f`, `--require`, `--import`), as a folder
given to an interpreter (`tsx dir/`, `node --test dir/`: what is in it runs) or to a test runner (`pytest <folder>`), by a
module path searched in `PYTHONPATH` (`PYTHONPATH=<folder> python3 -m mod`) or by `python3 -m runpy <file>`. What an
interpreter's own program string loads (`node -e "require('./f')"`, `python3 -c "exec(open(...))"`) stays the stated limit.
The record covers a pull request that changes no file a held sign file names, as a path, a name, a folder (`kubectl
apply -f manifests/`, `helm upgrade app charts/app`), a glob or a variable path (`lib/*.sh`, `. lib/$h.sh`, whose folder
is named), a module path (`python3 -m tools.release`) or in another case.

The package scripts are also read from the work area as it is, not only from the commit the run began at. A script the
agent added or changed, anything it calls (through `npm run`, `yarn`, `pnpm`, `run-s`, `run-p`, `npm-run-all`,
`concurrently`, `lerna run`, `nx run`, `nx run-many`, `turbo run`), its pre and post steps, and the lifecycle scripts
an install, a pack or a version runs, are the agent's own writing: the command that runs them is refused with the
script's name and the way out (ask the owner to look at it, or run the tool directly); a `run` of a name no package
file holds is refused. A check that reaches a release word through any of those runners, runs a program file (`.ts`,
`.mts`, `.cts`, `.cjs`, `.mjs`, `.pl`, `.php`, and the interpreters' other files) that holds one, or fetches a package to
run (`npx <package>`, `pnpm dlx`, `npm exec`) that is not one of the project's own dependencies or the usual tools it
installs for itself, is not in the closure. A program file of those kinds that holds a release word is not run typed
either.

npm's own `test`, with no check set, runs by name only as any other plain check does: when what it calls is clean (no
release word, no program file holding one, no package fetched to run). A check the owner sets (`test_cmd`,
`fast_check_cmd`, `format_cmd`, a gate) runs by name only when it and what it calls are clean, whether it reaches a
release script by a literal `npm run` or through `run-s`, `concurrently` and the like, and doctor says so; a script the
owner lists by hand (`agent_scripts_ok`) or the plan names is trusted as written, and what it calls only when clean.

A script that changes a database or its data is never one an agent runs by name from the closure of plain checks, even
when a pull request workflow runs it: one named for the data it changes (`db:*`, `migrate`, `seed`, `reset`, `drop`,
`bootstrap`, `rollback`, `restore`) or whose text runs a migration or a data command (`prisma migrate`, `knex`,
`sequelize`, `typeorm`, `alembic`, `flyway`, `liquibase`, `rails db:`, `manage.py migrate`, `psql`, `mysql`,
`mongosh`), and any script that calls one. Set-up's question lists them as not run by agents, because they change
data; what a check the owner set or the plan names calls is run by name only when it is not one of them.

A test runner takes the files it is given in; it does not run them as scripts. `pytest tests/test_a.py` (a test file
the run just wrote), `pytest -c pytest.ini` and `python3 -m pytest tests/test_a.py::test_x` are let through; what is
hidden or refused under a folder given to a runner stays refused, and the same file run by an interpreter (`python3
tests/test_a.py`) is the agent's own writing and is not run.
