# Contributing

> **Kilburn**: From functional spec to finished software.

This page gets you the rules a change keeps, the checks to run before you push, how to push and how to describe the
change, for anyone changing the kit itself. Thank you for helping; the kit is small on purpose, so please keep it that
way.

## Before you start

### Your first change, in short

1. Fork the repository on GitHub, then clone your fork: `git clone ADDRESS-OF-YOUR-FORK kilburn`.
2. You need Python 3.9 or newer, `git` and `ruff` (the checker of style: `python3 -m pip install ruff`, or `uv tool install ruff`); `uv python install 3.9.6` adds the oldest supported Python.
3. Start a branch (`git checkout -b my-change`), make the change, then `ruff format scripts tests examples cloud` and `ruff check scripts tests examples cloud`, the same folders the fast set checks.
4. Run the fast set: `python3 tests/fast.py` (the section "Run the checks" below says how long it takes).
5. Add one note under `changes/`, in the form of the others; `python3 scripts/factory.py scan changes/NOTE.md` checks it.
6. Commit, push the branch to your fork and open a pull request against `main`.

`tests/push.py` is the maintainers' own upload tool for their working branch; a contributor opens a pull request instead.

## 1. Keep to the rules a change keeps

Seven rules decide whether a change is accepted. Some are held by tests (the ceilings in rule 5 above all); a reviewer
holds the rest.

1. **Evidence from GitHub only.** A decision may depend on what GitHub shows (accounts, labels, pull requests, checks,
   reviews, merges), never on text an agent wrote about itself.
2. **Fail closed.** A missing token, an unreadable response or an unknown state stops the card for a person; it never
   passes it.
3. **A test for each rule.** Put the pure decision in `scripts/sfk/flow.py` and test it in `tests/test_flow.py`; test
   the loop end to end with the in-memory GitHub in `tests/fake.py` (`tests/test_runner.py`).
4. **Standard library only**, Python 3.9+. Start a subprocess through `common.run`, which never lets a child wait on a
   terminal; the few that do not (the model adapters, the classifier, the carried-approval git reads) give the child
   its input or close it themselves.
5. **Small.** The core is what decides, and nothing else: `scripts/factory.py` and `scripts/sfk/`, which hold the
   runner, the merge job, the flow, the gates, the hook, approvals, release, the sandbox and the page as computed, with
   what they cannot work without (the settings, GitHub, the model adapters, the plan check and the queue). A module is
   core when a verdict, a landing, a refusal or a process the kit starts depends on it: reading stands beside the core
   and what returns a refusal is core; the page as computed is core and the page as drawn is not; a report that sends
   nothing back stands beside the core and the call that reopens a card is core. A limit on what must be audited is
   worth more when only what decides is inside it. Beside the core stand packages of their own, each a whole feature
   with a narrow way in: `scripts/adoption/` (adopting an existing project), `scripts/codemap/` (the code map), `scripts/commandline/` (the command line's definitions and help text),
   `scripts/kitkeeping/` (the kit maintainers' own tools), `scripts/maintainers/` (the maintainers' release commands), `scripts/mapquery/` (asking a built code map: find, paged
   lists), `scripts/onboarding/` (set-up, install and the interview), `scripts/planning/` (what helps write a plan,
   and what reports how a spec has aged), `scripts/prompting/` (what an agent is told), `scripts/readers/` (the language readers: one file in, names, imports and
   kind out), `scripts/reporting/` (what tells someone what happened and decides nothing), `scripts/management/` (the run records, the roster, the owner's controls and the hand-over between chat sessions (what a control holds back is core)), `scripts/inbox/` (what the owner or an agent says to the factory, kept as said, proposed and confirmed (nothing in it is an instruction before the owner's press, which the core holds)), `scripts/modelchoice/` (asking each model tool which levels it offers (which level a run takes is decided in the core)), `scripts/analysis/` (a model-written description of the code, dated and checked against quoted lines (advice only: nothing that decides reads it)), `scripts/infra/` (the probe of what the owner's wrapper mounts and allows, and the helpers of the infrastructure card (what refuses is core)), `scripts/pace/` (the owner's pace of work as a command and its words (the number of agents that binds is decided in the core)), `scripts/circling/` (the words for work that goes in circles and for the drill (what counts as the same failure, the hold and the park are core)), `scripts/setupguard/` (what guards set-up and install against a second run, a hard kill and a half-made state (every refusal is core)), `scripts/secretshapes/` (what a secret looks like, as a table of shapes and a reader of a whole key block (whether to withhold or refuse is core)), `scripts/protection/` (what `protect` says and does around a branch that already has rules of its own (what the factory's protection is and must keep is core)), `scripts/freshstart/` (taking over a project that already has its own way of working with coding agents: it looks, lists, asks, words and copies (the call and every refusal are core)), `scripts/agentguard/` (what the guard judges of code an agent writes and runs, each kind refused only when the settings name it (whether a command runs is core)), `scripts/reviewing/` (a review's blocker lines read as data, their words and the page line for suggestions (what a review does to the work is core)), `scripts/planchange/` (opening a plan change: the kept card, the lookup of its pull request and the restore of the owner's files (whether a card is closed or reused is core)), `scripts/hostos/` (what differs on the computer the kit runs on, and the one seam that says which it is (whether an agent may start is core)), `scripts/namesearch/` (the search of names on a large main, in pieces (what is held and refused is core)), `scripts/plandecide/` (what decides a line of a plan or a spec, a table's rows and the lookup of names (what is refused is core)), `scripts/releasing/` (the published version written into the kit's own files (whether a release may be made is core)), `scripts/rerun/` (the kit's own rerun of the acceptance tests and the report it reads (whether a change may land is core)), `scripts/readback/` (the builder's read-back before a build, checked against main and the code map (what holds a build is core)), `scripts/goalcheck/` (the independent goal check on the delivered version: the journey and its control run and read (whether the goal is verified is core)), `scripts/brief/` (the task's brief as every role reads it, its signature and the reader of the runner's round lines (what voids and what is refused is core)), `scripts/chatstart/` (the first day through a chat: the check of the computer, the questions, the practice walk and the hand-over for the next day (what may land is core)), `scripts/monitoring/` (the monitor's table and the replay of a review: reports that decide nothing), `scripts/depspecs/` (the reader of a project's dependency specifications (what is refused is core)), `scripts/evidencewords/` (the text a reviewer is given about what a change reaches and the list of what to try again (what counts as evidence is core)), `scripts/projectasks/` (what set-up asks about the project itself: its own checks, the shape of its repository and whether its tests notice a fault (what is required and refused is core)), `scripts/lessons/` (what the factory proposes to teach its agents: it reads comments, groups refusals and words one line (what a grade refuses about lessons, and the owner's approval, are core)), `scripts/hiddenproof/` (the proof that the hidden checks catch a planted fault: it plants, runs the core's own grade on a scratch copy and reports (which checks are hidden and what is refused is core)) and `scripts/teampack/`
   (the reader of a team's own packs and what each part would have the kit read or run; the checks and proofs of a
   pack's parts are core). Code is never moved out one function at a
   time to dodge the count. Count the core with `cat scripts/factory.py scripts/sfk/*.py | wc -l` and a package with
   `cat scripts/<name>/*.py | wc -l`. Add no line you can avoid; look for a line to remove beside every line you add;
   a feature that does not fit belongs in a separate project that calls the kit. Never pay for code by cutting the
   words that explain it.
   Where each kind of code lives, said once here and not in the lines below, which a release rewrites:
   The core is what decides. A ceiling that main states is raised only by the owner's own decision, in a change that
   does nothing else.
   The command line. `scripts/commandline/` holds the command line's plumbing: it maps arguments to calls and prints,
   and decides nothing about what lands. A refusal about how the command was typed is the command line's; a refusal
   that reads the project's state, settings, GitHub or a tree and then refuses is the core's. A package that owns a
   command carries that command's entry in its own `command.py`, and the command line only names it and asks it;
   who may run a command (the owner-only list and the refusal inside an agent) and the main-branch check stay in
   the core, before the command line is reached.
   Planning. `scripts/planning/` helps write a plan and reports (which commits touched a task's files since its
   spec); it decides nothing. What sends a card back (where a task landed, the manifest of its paths, which cited
   path a later commit removed) is computed in the core, beside the names the map no longer has (`codemap.landing`,
   `codemap.manifest`, `codemap.removed`, `codemap.gone_names`), and a report that cannot tell reopens nothing. A
   formatter is given only its own kinds of file.
   Prompting. `scripts/prompting/` is what an agent is told: advice to a model, deciding nothing about what lands,
   and laying the evidence out as text is its work. What decides stays in the core: the role tables, the fence round
   untrusted data (with what keeps a string from closing it) and the refusal to show an agent the hidden checks
   folder.
   Reporting. `scripts/reporting/` tells someone what happened and decides nothing about what lands: the page as
   drawn, the sentences that say where a project's agents run, the words of a halt, of a waiting side, of a stopped
   queue, of a failed full run, of servers that never start, of the agent count and of a refused press. A subject's
   own page words live in that subject's package, not here.
   Kit keeping and maintainers. The kit's own maintenance tools (`scripts/kitkeeping/`) and what its maintainers run
   to make a release (`scripts/maintainers/`, with the list of landed notes the public copy rewrites and the check
   that none is left) are not part of what a project runs.
   Map query. Asking a built map is not building it: `scripts/mapquery/` holds `map find`, the paged lists and the
   questions put to a built map.
   Onboarding. `scripts/onboarding/` is set-up, install and the interview: the first hour, not what decides. Set-up
   on a project with a past finds what is there and says it before it writes anything; the owner's command that
   records where a project's agents run is asked there as set-up's questions are.
   Team packs. `scripts/teampack/` is what a team adds to the kit, not what decides; the checks and proofs of a
   pack's parts are core.
   The core and each package have a ceiling, stated once in its decision line below. A ceiling that main states may
   only fall, except by the owner's own decision, which lands alone on main as a `Ceiling raised` line beside the
   decided one; the release that follows writes one line again. A package main does not have yet states its number when it is first decided, and may be raised before its
   first landing only by a second line, `- <name>: Ceiling raised: N lines, by <who>, in <when>, because <why>.`, kept
   beside the first and never in its place; a further raise needs a further line; from its first landing on, a
   ceiling may only fall. The core's number is main's until the next release, which
   lowers every ceiling to what its folder then holds, rounded up to the next hundred. One test
   (`tests/test_ceilings.py`) reads the numbers from the lines below, counts each folder and fails above its number;
   it fails a number higher than the one main states for the same folder (a change may not edit its own judge), and
   a line edited upward instead of followed by a raised line.
   - core: Ceiling decided: 27,000 lines, by the maintainers, in the release that carried this work, because it held
     26,998 when the work landed: the next hundred above.
   - adoption: Ceiling decided: 1,900 lines, by the maintainers, in the release that carried this work, because it held
     1,821 when the work landed: the next hundred above.
   - agentguard: Ceiling decided: 700 lines, by the maintainers, in the release that carried this work, because it held
     697 when the work landed: the next hundred above.
   - analysis: Ceiling decided: 1,000 lines, by the maintainers, in the release that carried this work, because it held
     981 when the work landed: the next hundred above.
   - brief: Ceiling decided: 400 lines, by the maintainers, in the release that carried this work, because it held 380
     when the work landed: the next hundred above.
   - chatstart: Ceiling decided: 5,600 lines, by the maintainers, in the release that carried this work, because it held
     5,595 when the work landed: the next hundred above.
   - circling: Ceiling decided: 200 lines, by the maintainers, in the release that carried this work, because it held
     195 when the work landed: the next hundred above.
   - codemap: Ceiling decided: 2,800 lines, by the maintainers, in the release that carried this work, because it held
     2,780 when the work landed: the next hundred above.
   - commandline: Ceiling decided: 600 lines, by the maintainers, in the release that carried this work, because it held
     538 when the work landed: the next hundred above.
   - depspecs: Ceiling decided: 100 lines, by the maintainers, in the release that carried this work, because it held
     100 when the work landed: the next hundred above.
   - evidencewords: Ceiling decided: 200 lines, by the maintainers, in the release that carried this work, because it
     held 140 when the work landed: the next hundred above.
   - freshstart: Ceiling decided: 13,300 lines, by the maintainers, in the release that carried this work, because it
     held 13,241 when the work landed: the next hundred above.
   - goalcheck: Ceiling decided: 250 lines, by the maintainers, in the release that carried this work, because it held
     245 when the work landed: the next hundred above.
   - hiddenproof: Ceiling decided: 200 lines, by the maintainers, in the release that carried this work, because it held
     146 when the work landed: the next hundred above.
   - hostos: Ceiling decided: 400 lines, by the maintainers, in the release that carried this work, because it held 399
     when the work landed: the next hundred above.
   - inbox: Ceiling decided: 1,300 lines, by the maintainers, in the release that carried this work, because it held
     1,229 when the work landed: the next hundred above.
   - infra: Ceiling decided: 1,500 lines, by the maintainers, in the release that carried this work, because it held
     1,478 when the work landed: the next hundred above.
   - kitkeeping: Ceiling decided: 800 lines, by the maintainers, in the release that carried this work, because it held
     712 when the work landed: the next hundred above.
   - lessons: Ceiling decided: 300 lines, by the maintainers, in the release that carried this work, because it held 220
     when the work landed: the next hundred above.
   - maintainers: Ceiling decided: 250 lines, by the maintainers, in the release that carried this work, because it held
     250 when the work landed: the next hundred above.
   - management: Ceiling decided: 2,500 lines, by the maintainers, in the release that carried this work, because it
     held 2,462 when the work landed: the next hundred above.
   - mapquery: Ceiling decided: 500 lines, by the maintainers, in the release that carried this work, because it held
     498 when the work landed: the next hundred above.
   - modelchoice: Ceiling decided: 300 lines, by the maintainers, in the release that carried this work, because it held
     277 when the work landed: the next hundred above.
   - monitoring: Ceiling decided: 400 lines, by the maintainers, in the release that carried this work, because it held
     340 when the work landed: the next hundred above.
   - namesearch: Ceiling decided: 200 lines, by the maintainers, in the release that carried this work, because it held
     191 when the work landed: the next hundred above.
   - onboarding: Ceiling decided: 3,900 lines, by the maintainers, in the release that carried this work, because it
     held 3,860 when the work landed: the next hundred above.
   - pace: Ceiling decided: 200 lines, by the maintainers, in the release that carried this work, because it held 155
     when the work landed: the next hundred above.
   - planchange: Ceiling decided: 200 lines, by the maintainers, in the release that carried this work, because it held
     179 when the work landed: the next hundred above.
   - plandecide: Ceiling decided: 450 lines, by the maintainers, in the release that carried this work, because it held
     418 when the work landed: the next hundred above.
   - planning: Ceiling decided: 900 lines, by the maintainers, in the release that carried this work, because it held
     899 when the work landed: the next hundred above.
   - projectasks: Ceiling decided: 1,100 lines, by the maintainers, in the release that carried this work, because it
     held 1,018 when the work landed: the next hundred above.
   - prompting: Ceiling decided: 500 lines, by the maintainers, in the release that carried this work, because it held
     458 when the work landed: the next hundred above.
   - protection: Ceiling decided: 400 lines, by the maintainers, in the release that carried this work, because it held
     348 when the work landed: the next hundred above.
   - readback: Ceiling decided: 200 lines, by the maintainers, in the release that carried this work, because it held
     126 when the work landed: the next hundred above.
   - readers: Ceiling decided: 1,700 lines, by the maintainers, in the release that carried this work, because it held
     1,700 when the work landed: the next hundred above.
   - releasing: Ceiling decided: 100 lines, by the maintainers, in the release that carried this work, because it held
     82 when the work landed: the next hundred above.
   - reporting: Ceiling decided: 2,500 lines, by the maintainers, in the release that carried this work, because it held
     2,496 when the work landed: the next hundred above.
   - rerun: Ceiling decided: 450 lines, by the maintainers, in the release that carried this work, because it held 413
     when the work landed: the next hundred above.
   - reviewing: Ceiling decided: 400 lines, by the maintainers, in the release that carried this work, because it held
     346 when the work landed: the next hundred above.
   - secretshapes: Ceiling decided: 200 lines, by the maintainers, in the release that carried this work, because it
     held 198 when the work landed: the next hundred above.
   - setupguard: Ceiling decided: 700 lines, by the maintainers, in the release that carried this work, because it held
     641 when the work landed: the next hundred above.
   - teampack: Ceiling decided: 700 lines, by the maintainers, in the release that carried this work, because it held
     670 when the work landed: the next hundred above.
6. **One name, one function.** Before you add a setting, a helper or a branch name, search every module for one that
   already does the job. Two names for one thing is a defect. A setting removed in a release is added, in the same
   change, to the list of removed settings in `scripts/freshstart/oldkeys.py`, which a test holds to the history.
7. **Test the real path.** A test for a rule goes through the entry a person or the loop uses (a command, the runner's
   step, the merge job), with the in-memory GitHub. A test that builds its own rows or calls a helper nothing else
   calls does not count.

Count the core before you push: `cat scripts/factory.py scripts/sfk/*.py | wc -l` prints one number, and it must not be
above the core's ceiling in rule 5.

## 2. Run the checks

Run these before opening a pull request. The workflow in `.github/workflows/ci.yml` does not start by itself; it can
be started by hand from the Actions tab, or enabled once the repository is public (see
[docs/PUBLISHING.md](docs/PUBLISHING.md)).

```bash
python3 tests/fast.py                                  # before every push: about twelve to eighteen minutes on four cores, with git and main fetched
python3 tests/push.py                                  # the push: merges the head, runs the fast set, uploads the commit it tested
python3 tests/fast.py --python "$(uv python find 3.9.6)"  # the same under the oldest supported Python, 3.9.6 (push.py does it, and names it first)
python3 tests/full.py                                  # before a landing and in every go-ahead round: the full set
                                                       # a landing also runs it under 3.9.6: tests/full.py --python "$(uv python find 3.9.6)"
                                                       # (every machine once: `uv python install 3.9.6`)
ruff format --check scripts tests examples cloud && ruff check scripts tests examples cloud
python3 scripts/factory.py fragments check
python3 scripts/factory.py publish-check
```

You should see the fast set end with a line like `the fast set: 5179 tests in 634 seconds on 4 cores, ok`, `ruff` print
`All checks passed!`, and `fragments check` and `publish-check` end with no refusal. Without `main` fetched, the fast set says its change-note and ceiling checks were not checked.

To look at the kit without the whole suite, `python3 scripts/factory.py demo` walks three projects through every step in
about five minutes, up to about eight on a busy machine on four cores (it needs no socket), and `python3 tests/fast.py` is the fast set, about twelve to eighteen minutes on four cores, longer on a laptop, with `git` and `main` fetched (`git fetch origin main`). Measured on four-core Linux machines in November 2026;
yours will differ. The full set, `python3 tests/full.py`, takes much longer (about twenty-five
minutes when it was measured, below) and needs sockets to be allowed, `git`, and two Python versions when both are to be
checked (3.9.6 through `--python`). Where sockets are not allowed, each test that needs one is skipped with the reason
"sockets are not allowed here" (`needs_sockets` in `tests/helpers.py`), and nothing is skipped where they work.

The tests are run by the kit's own runner, `tests/fast.py` (`tests/full.py` runs it again in other ways); that is the
supported runner, and a test that holds under it may fail under pytest, which sets up a module's fixtures from the file a
test class is imported into. A reviewer in a sandbox that forbids sockets runs the fast set as it is, and every test that
needs a socket is skipped; the full set proves it with a pass of the fast set with every socket refused
(`python3 tests/fast.py --no-sockets`, which puts `tests/no_sockets/sitecustomize.py` on the path of each test process),
which must end with no failure. A test that opens a server or binds a socket carries `needs_sockets`
(`tests/test_sockets_marked.py` finds the usual ways it is missed, and that pass finds the rest), and no test needs the
network.

Two sets of tests: the fast set is every test not marked `@slow` (`tests/_paths.py`): it holds every attack test and one
whole walk, and runs on all the cores. The full set adds the walk's removal cases and the slowest real-repository
tests, and runs before a landing and in every go-ahead round. A new attack test is never marked `@slow`
(`tests/test_suite_split.py` fails if one is).

A landing runs `python3 tests/full.py`, in two parts. First every test of every file, slow ones included, one fresh
process per file on all the cores, with the fast set's closing checks (it is the fast set's runner with `--all`, and
takes the same `--python`, `-v` and `-f`). Then a leak pass: the tests that are not slow, all in one process (or two
halves, when one order would take more than ten minutes), in a fixed order and again in the reverse order; a test that
passes alone and fails in company is named with the file that ran just before it. It took about twenty-five minutes on
four cores when it was measured. `tests/push.py` still runs the fast set.

## 3. Push the commit

Push with `python3 tests/push.py`, never by hand. You should see it end with `pushed <branch>`.

`tests/push.py` refuses a tree with changes not committed, merges the branch's head, runs the fast set on the merged
tree and uploads exactly the commit it tested, only on a pass (a commit or an edit made in the checkout while the
checks run stops it: nothing is uploaded); when someone else pushed in the meantime it merges again and takes a second look at that
tree (the tests either side of the merge touched, the tests that hold the whole tree, and every closing check) before
it tries again (up to five times in all), because two pushes that each passed can fail together. It never forces.

## 4. Describe the change

Add one file under`changes/` for your change, in the form the others use; a change never edits `CHANGELOG.md`. Check the file for secrets and private details:

```bash
python3 scripts/factory.py scan changes/<your-file>.md
```

You should see `scan: 0 file(s) with hits`.

## Testing Kilburn

Kilburn is a beta and testers are wanted: [the known issues](docs/KNOWN-ISSUES.md) list what is already known, and [the roadmap](docs/ROADMAP.md) says in which version each is planned to be fixed. Try it in this order:

1. Watch `python3 scripts/factory.py demo` run the whole flow on your computer (about five minutes).
2. Walk [the first hour](docs/FIRST_HOUR.md) on a practice project: one practice card, from nothing to landed.
3. Only then set it up on a project of your own.

What to send back: what you did, what you saw and what you expected, the line that `factory doctor` prints starting `info    kit:` (it says which version and which files you ran), and the exact words of any refusal. Send it as a GitHub issue; the failure report form asks for these. A security problem goes by the private form that [SECURITY.md](SECURITY.md) describes, never in an issue.

## If something goes wrong

- `tests/push.py` says "commit or put away your changes first": only what is committed is pushed and tested, so commit
  and run it again.
- It says "the merge with the head of the branch needs your hand": someone else changed the same lines. Resolve the
  conflict, commit, and run it again; it merges and tests the head once more.
- It says `lint check: REFUSED` or `lint format: REFUSED`: run `ruff format scripts tests examples cloud` and fix what
  `ruff check scripts tests examples cloud` names, then commit.
- A test says a folder "has more lines than its ceiling": rule 5 states each ceiling, and only the owner raises one.
  Remove a line beside every line you add.
- A page test names a word or a heading: the standard is in [docs/README.md](docs/README.md).

## Next

- Report a vulnerability privately, as described in [SECURITY.md](SECURITY.md).
- Publish the repository, enable the workflow and cut a release: [docs/PUBLISHING.md](docs/PUBLISHING.md).
- Learn how the kit's pages are written and which word means what: [docs/README.md](docs/README.md).
