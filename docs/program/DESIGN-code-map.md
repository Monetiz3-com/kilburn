# Design: a code map for the Software Factory Kit

This is a plan, as of 26 November 2026, for the code map, the design wave 19 built from; status: built in the third landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Read at kit main `287ae44` (core 21,137 lines of 21,500). Every claim in section 1 was read in the files named.
Numbers marked *measured* were run here; the rest are estimates and say so.

## 0. The answer in ten lines

- **The owner's suspicion is right.** The kit does not read code structure. No `ast`, no import scan, no symbol
  list, no tests-of-an-area index, no call or co-change data. (`grep` for ast, ctags, symbol, tree-sitter over
  `scripts/` and `docs/`: nothing.)
- What it knows about code today is **`.factory/as-is.json`** (`adopt.py`): what landed (`Task:` lines), open PRs,
  planning docs and the paths they name that do not exist, the gate run twice, the passing tests. It is facts
  *about the process and the docs*, not about the code.
- The "map" that `install.py` writes (`map_block`, `MAP_LINES = 100`) is a **list of the kit's skills** put in the
  tool's instruction file. It says nothing about the project.
- Task `paths`, task `size` and the "pattern, file and line" in a spec are **written by a model from whatever it
  read**. The kit checks their *shape* only (relative, no `..`, size 1..400), never against the code.
- Memory between sessions is **GitHub state plus `.factory/lessons.md`** (100 lines, global, about process misses).
  Nothing is kept per area of the code. A new session re-reads the folders.
- The design below adds a computed, committed, incremental **code map** under `.factory/map/`. The builder is a
  stand-alone tool of about 2,300 lines **outside** the 21,500-line core. The core grows by about 250 lines.
- It is deterministic and costs no model tokens. A model may add marked, dated one-paragraph summaries beside it.
- It will not give a call graph through dynamic dispatch, nor meaning. It says so, with numbers, on its first page.
- Cold build on a very large project (the arithmetic below uses ten million lines as a plain example): a few
  minutes (estimate). Incremental: under two minutes (estimate).
- Eight small tasks, each useful alone. The first is an inventory plus a plan-check size rule.

## 1. Inventory: what exists

### 1a. What the kit knows about a project's code, and where it is stored

| Knowledge | Where it is made | Where it is stored | About code structure? |
|---|---|---|---|
| Which tasks landed | `tasks.landed` reads `Task:` lines on main | derived each time; copied to `.factory/as-is.json` | No: about the process |
| Older commits with no `Task:` | `adopt.history` (capped at `COMMIT_CAP = 500`, only shas) | `as-is.json` | No: sha list only |
| Open PRs, author, size, check class | `adopt.open_pull_requests` | `as-is.json` | No |
| Planning docs, size, age; files they name that are missing | `adopt.documents` (`PATH_MENTION` finds backticked paths) | `as-is.json` | Only "this path exists / does not" |
| Gate twice, must-keep tests | `adopt.gate`, `adopt.must_keep` (run `test_cmd`, `must_keep_cmd`) | `as-is.json` | Test *names that pass*, not which code they cover |
| Evidence class of each check | `adopt.evidence_class` (regex on the command) | `as-is.json` | No |
| Risky paths | settings `risk_paths` (globs to labels), by hand | `.factory/config.json` | Hand-written globs |
| Language and commands | `common.py` profiles (pytest, vitest, jest) for `acceptance_test_cmd` | config | Command defaults only |
| Test-file shape | `evidence.TEST_FILE` regex | code | Filename rule used to list "tests changed" in a review |
| Product vs docs | `health.is_product` (not under `NON_PRODUCT`, not `.md`) | code | One yes/no per path |

Nothing else. There is no module that opens a source file to look inside it. `adopt` on a half-built project
produces a list of *what the factory has and has not done*, which is useful for process and silent on structure.

### 1b. What each agent is given at the start, and how its context is bounded

The prompt is built in `agents.prompt`. Pieces:

| Piece | Source | Bound |
|---|---|---|
| Role line, issue number, title | card | none needed |
| Card body (goal, acceptance) | the issue, comments stripped | none; one card |
| Skills | `agents.skills`: `ROLE_SKILLS` (builder: `build`, `small`, `evidence`), read from main | about 50 lines each |
| Lessons | `agents.lessons`: one section of `.factory/lessons.md` from main | `lessons_max_lines` = 100 |
| Finishing rules | `FINISH[role]`: where to push, how to open the PR | fixed |
| Retry data | `untrusted_section`, runner-read failures | `RETRY_LIMIT = 12000` chars |
| Reviewer evidence | `evidence.gather` and `render`: spec, changed files, tests changed, checks, diff | `DIFF_LIMIT = 60000` chars |

What bounds what an agent *touches*: `agents.task_scope` reads the task's `paths` from `docs/tasks/<id>/task.json`
**on main** and the hook refuses a write outside them; `mergejob.scope_problems` refuses a PR with a file outside
the manifest's `paths`. A manifest with no paths fails the launch.

What bounds what an agent *reads*: **nothing from the kit.** The hook blocks reads of secrets and records, not of
code. The build skill says "build only inside the files the spec names" and `memory.md` says "load only what this
job needs... do not read the whole repository". Those are instructions, not limits.

The worktree is a full checkout (`agents.worktree`: `git worktree add`). `docs/DESIGN.md` says "sparse worktrees
limited to the task's paths" for large repositories; **that is design text only. `grep sparse` over `scripts/`
finds nothing.** On a repo of millions of lines that is a disk and time cost per card. Out of scope here; noted in
the follow-ups.

### 1c. How knowledge survives between sessions today

| Mechanism | What it holds | Limit for a big project |
|---|---|---|
| Card, PR, comments on GitHub (`memory.md` steps 4 to 8) | Where *this job* stands | Good. Per job only |
| Spec on main (`docs/tasks/<id>/task.json`, `contract.md`, acceptance tests) | What one task promised | Per task. Never says what else is in the area |
| `.factory/lessons.md` (`learn.py`) | A process miss seen on two cards, one line each, 100 lines | Global. Cannot hold facts about 100 areas |
| `.factory/as-is.json` | Process and doc facts at adoption | Written once at adoption; has no code facts |
| Plan files: `docs/plan/requirement.md`, `docs/program/PRD.md`, `docs/plan/wave-<n>.json` | Requirements, architecture prose, tasks with `paths` | Prose written by a model. `plan-prd` forbids file paths in the PRD |
| Flow skills on main | How to do each step | No project facts |

The rule `memory.md` states, "a recalled note is evidence to check; the rules and lessons on main decide", is the
right rule. It has nothing to apply to, because no per-area record exists.

### 1d. What keeps a task small enough for one context

| Guard | Where | What it really checks |
|---|---|---|
| Wave of at most `wave_size` = 5 tasks | `plan.wave_problems` | Count of tasks |
| `size` between 1 and 400 predicted changed lines | `plan.task_problems` | A number the model wrote |
| PR over 400 changed lines flagged | page, `small.md` | After the fact, on the real diff |
| `paths` relative, no `..`, no control chars | `tasks.path_problem` | Shape only |
| No card opened on the same files as a live card | `queue.clash`, `queue.overlap` | A pattern is matched against the other path; two patterns are judged by their literal starts, so a doubt over-blocks. `**/x.py` overlaps everything |
| Three attempts, re-cut, other family, park | `flow.py`, `runner.py` | Reaction to failure |
| Wave `limits`: `new_files`, `new_packages` | `limits.py` | Additions only |

All of them check what a task *says*. None checks it against the code.

## 2. The gap, on a very large project

Take a requirement: "customers can export invoices as PDF". On the owner's project it touches billing, a
document service, the web app, a job queue and the mobile client.

| Scenario | What happens today | What goes wrong |
|---|---|---|
| **Choose task paths.** Wave task needs `paths`; the spec writer repeats them in `task.json` | A model greps and guesses globs. Nothing checks they match a file | A glob that matches nothing, or too much (`src/**`). The hook then blocks a needed file: a builder attempt is spent on an out-of-scope refusal. Three of those park the card |
| **Find the tests of an area.** Spec says "find the pattern, name file and line" | The writer greps, again every session | It picks a test far from the code, or invents a new pattern the skill forbids. `evidence.TEST_FILE` only labels files *after* a diff exists |
| **What else calls this?** A task changes `parse_invoice()` | The task lists files it may change. Nobody lists who depends on them | The change passes its own acceptance tests and breaks a caller in another area. The gate may catch it late; `must_keep` only helps if a test covers it. The reviewer sees only the diff (`evidence.gather`) |
| **Size a task.** `size` is a guessed number | `size` of 120 on a path set that holds 60,000 lines passes | The builder reads far more than it can hold. The 400-line PR rule fires only after the work is done |
| **Do not re-read folders every session.** | `memory.md` says load only what is needed; no index to load from | Each card repeats the exploration. Tokens go on rediscovery, and two cards may find different answers |
| **A requirement touching five areas.** | `plan-tasks` says cut by outcome, thin end-to-end first | Nothing says which areas the thin path crosses, what order they depend in, or whether two tasks collide in coupled code. `queue.overlap` sees folder names, not imports |
| **Parallel cards.** | One card per non-overlapping path prefix | Prefix overlap is blunt: two cards in different folders that import each other run together; two in the same folder with no shared files wait |
| **Half-built adoption.** `adopt` | Lists docs against files that exist | Cannot say "documents claim billing is done, yet the billing area has 2 tests and 4 files over 3,000 lines" |
| **Owner questions.** | The page says what waits | Cannot say in plain words how big the project is, which parts are largest or untested |

Root cause in one line: the kit has a good *process* memory (GitHub, main, lessons) and **no structural memory of
the code**, so every model session pays to rebuild one, and no check can hold a plan against the code.

## 3. The design

### 3.0 Principles (the constraints, applied)

1. **Computed, never written.** A script derives every fact from git blobs. A model never edits those files.
2. **Read from main, never the working tree.** Same as `agents.lessons` and `agents.skills`: `git show
   refs/remotes/origin/main:...`. A change cannot edit its own judge.
3. **Names the commit it describes.** Every file says which commit. A stale area is flagged; using it is refused.
4. **Incremental by blob hash.** Git already gives a content hash per file. Unchanged blob, no work.
5. **Small to read.** Three levels, each a bounded view. No giant file.
6. **Honest about precision.** Every file record says how it was read: `ast`, `scan` or `size`.
7. **Stdlib only, Python 3.9+.** Optional helpers (ctags, `go list`) are used when present, labelled, never needed.

### 3.1 Where it lives

```
.factory/map/
  map.json            top: commit, settings digest, area list with one-line stats, limits table
  top.md              the one-screen page, generated from map.json (read by agents, shown to the owner)
  areas/<area-id>.json  one file per area (files, symbols, imports, tests, history)
  notes/<area-id>.md  agent-written notes, form-checked (section 3.7)
```

- Area id is the area's root path with `/` as `__` (`services__billing`).
- All of it is in the repository, so every agent on every machine reads the same bytes from main
  (CONTRIBUTING rule 1). Nothing decides from a local file.
- It lands through the factory's own change (section 3.8).
- Size on an example of ten million lines (estimate): 75,000 to 125,000 files at about 250 bytes a record is **about 25 MB** in
  60 to 200 area files. Files under 30 lines with no public symbols fold into a count per folder, which cuts it
  a third. Churn is bucketed and coupling rounded so the bytes do not change on every commit.

### 3.2 How areas are found without a model

An **area** is the nearest unit that has its own build, test or package identity. Rules, in order, all
deterministic:

1. A folder holding a build manifest is an area root: `pyproject.toml`, `setup.py`, `package.json`, `go.mod`,
   `Cargo.toml`, `pom.xml`, `build.gradle*`, `*.csproj`, `CMakeLists.txt`, `composer.json`, `Gemfile`,
   `BUILD`/`BUILD.bazel`. Nested manifests make nested areas; a file belongs to the deepest one.
2. Workspace files add roots: `package.json` `workspaces`, Cargo `[workspace] members`, `go.work`, `pnpm-workspace.yaml`,
   Maven `<modules>`, Gradle `include`.
3. Files under no manifest go to the top-level folder (`src/`, `app/`, `lib/`...), and if there is none, to `root`.
4. **Too big:** an area over `map_area_max_lines` (default 60,000) or 400 files is split by its subfolders, repeatedly,
   until each part is under the cap. A folder that cannot split (one flat folder) stays and is flagged.
5. **Too small:** siblings under 500 lines merge into `<parent>/(small)`.
6. Vendored and generated code is not an area: folders named `vendor`, `node_modules`, `third_party`, `dist`,
   `build` (only when the manifest rule did not claim them), files with `Code generated`, `@generated`,
   `DO NOT EDIT` in the first 5 lines, minified files (mean line over 300 chars) and blobs over 1 MB. They are
   counted as `skipped: <reason>` with line totals, so the owner sees "2 million lines generated or vendored, not read".

Target: 40 to 150 areas on a very large project. The top view groups areas by their first path segment so it shows
at most 30 rows.

### 3.3 What each level holds

**Project level (`map.json` and `top.md`, one screen, under 60 lines)**

| Field | Example (invented) |
|---|---|
| `commit`, `built_from_settings` digest | `a1b2c3d4e5f6` |
| Totals: files, lines, bytes by language | Python 41%, TypeScript 33%, Go 11%, other 15% |
| Areas: count; largest 12; untested (no test file found by imports or naming) | `billing` 1,500,000 lines, 3 tests |
| Entry points count; where they are | 9 services, 2 CLIs |
| Hot spots, top 10 (churn x size) | `billing/ledger.py` 4,100 lines, 61 commits in 180 days |
| Files too big for a context, count and worst 5 | 37 files over 1,500 lines |
| Area graph: top 15 area-to-area import edges, cycles named | `web -> billing (212 imports)` |
| **Limits table:** imports resolved per language, lines skipped, languages read at `size` precision only | "TypeScript: 71% of imports resolved" |

**Area level (`areas/<id>.json`, drilled by `factory map show <area>`)**

| Field | How computed |
|---|---|
| Root, languages and lines, file count | `git ls-tree -r` plus blob scan |
| Entry points | Python: `if __name__ == "__main__"`, `__main__.py`, `console_scripts` and `[project.scripts]`; Node: `main`, `bin`, `scripts` in `package.json`; Go: `package main`; Rust: `src/main.rs`, `[[bin]]`; Java: `public static void main`; Docker `CMD`/`ENTRYPOINT`. Each with file:line |
| Public symbols, top 60 by inbound use, plus total | file section below |
| Imports out / in, by area and counts; the files behind the heaviest 10 edges | file-level import records, resolved to files |
| Tests exercising the area | Test files by `evidence.TEST_FILE` that (a) import the area's files, or (b) match by name (`test_x.py`, `x_test.go`, `x.spec.ts`, `XTest.java`, `tests/` mirror path). Each list entry says `by: import` or `by: name` |
| Untested files | files with no importing test and no name match |
| Co-change | Files that change in the same commits, from `git log` (3.4) |
| Hot spots, owners | from history (3.4) |
| Files over `map_file_context_lines` (default 1,500) | by line count |
| Build and test commands, **each with the file and line it was found in** | `package.json` scripts (`test`, `build`, `lint`), `Makefile` targets, `pyproject` pytest config, `tox.ini`, `go test ./<area>/...`, `cargo test -p <name>`, `mvn -pl`, `gradle :<module>:test`. If none found: `not found`, never guessed |
| Notes and summary | section 3.7; marked as model words |

**File level (a record inside the area file)**

`{path, lang, lines, bytes, blob, precision, symbols:[{name, kind, line}], imports:[{to, names, line}],
test_for:[...], too_big}`. `blob` is the git blob hash. `precision` is `ast`, `scan` or `size`.

### 3.4 How each language is read

| Language | Method | Symbols | Imports | Precision |
|---|---|---|---|---|
| Python | `ast.parse` (stdlib) | top-level `def`/`class` not starting `_`, `__all__`; line numbers | `import`, `from x import y`, relative imports, resolved to files by package layout; attribute names used on imported aliases | `ast`. A file that fails to parse is `scan` with the error recorded |
| JS / TS (incl. JSX/TSX) | Line rules (compiled regexes, comments and strings stripped crudely) | `export function/class/const/default`, `module.exports` | `import ... from`, `require(`, dynamic `import(` marked `dynamic`; relative paths resolved; `tsconfig` `paths` and `package.json` workspace names read when present | `scan` |
| Go | Rules | capitalised top-level `func/type/var/const` | `import` blocks; `go.mod` module path used to resolve to folders | `scan` |
| Java / Kotlin | Rules | `public class/interface/enum`, public methods counted | `import a.b.C` resolved by `package` declaration to folder | `scan` |
| Rust | Rules | `pub fn/struct/enum/trait/mod` | `use crate::`, `mod x;` | `scan` |
| C / C++ | Rules | none reliable; header prototypes only, flagged low | `#include "x.h"` resolved by relative path or include dirs from the build file if simple; `<...>` recorded external | `scan` (low) |
| Ruby, PHP, C#, Swift, others in a small table | Rules table of three regexes each | classes and functions | `require`, `use`, `using`, `import` | `scan` |
| Anything else | Line count and size only | none | none | `size` |

Optional helpers, used only if found on PATH and recorded as `source: ctags` or `source: go list` on each record
they improve; the build never fails without them: `ctags --output-format=json` for symbols in the languages above,
`go list -json ./...` for exact Go imports, `cargo metadata` for crate dependencies. A project that already emits
a SCIP or LSIF index could be read later as a third source; not in this design.

Imports that cannot be resolved are kept as `external:<name>` or `unresolved:<text>`. The share resolved per
language goes into the limits table. That number is the honest accuracy statement.

### 3.5 History: coupling, churn, owners

One `git log --name-only --no-merges -M --format=@%H%x09%an%x09%ct --since=<map_history_days>` over at most
`map_history_commits` (default 20,000; 365 days). Computed from it:

- **Co-change.** For commits touching 2 to 40 files (bigger ones are mass edits and are dropped), count file pairs.
  Keep a pair when it co-occurred at least 5 times and in at least 30% of the rarer file's commits. At most 5 partners per file.
  Area-to-area co-change is counted the same way and is cheap.
- **Churn and hot spots.** Commits touching a file in 180 days, bucketed `low / med / high`; hot spot = rank of
  churn x lines. Top 10 per area, top 10 for the project.
- **Owners.** Top 3 author names by commits in the window, with share. Names only, no emails (the kit's privacy
  scan treats an email in a published file as a finding). `map_owners: false` turns it off. It is "who changed
  this", not "who is responsible today".

History is recomputed every build (windows expire, so exact incremental updates are not worth it) but the numbers
are quantised, so an area file's bytes change only when a bucket changes. Honest limits: squash-merge workflows
hide coupling inside one commit; bot and formatting commits add noise; a rename outside `-M` similarity loses
history; coupling is correlation, not dependency.

### 3.6 The staleness rule

- `map.json` holds `commit` (the main commit it describes) and a digest of the settings that shaped it.
- Each area file holds `commit` and an `area_digest` (hash of the sorted blob hashes of its files).
- **Fresh** for an area = no file in the area differs between `map.commit` and main:
  `git diff --name-only <map.commit> main -- <area root>` is empty. This is one git command per area asked about.
- `factory map check` exits 0 (fresh), 1 (some areas stale; lists them with how many files changed) or 2 (no map, a
  bad file, or a settings digest mismatch).
- **Consumers:**
  - `plan check` **refuses** a task whose areas are stale (plain reason, section 3.9).
  - The runner **waits** a card whose task area is stale, as a named wait, not an attempt (PRD rule 8), and
    queues a map refresh. The agent never gets a prompt section it cannot trust.
  - An agent reading by hand sees the line `The map describes <sha12>; <n> files of this area changed since.`
- A map older than main but with the area untouched stays fresh. On a busy repo most areas stay fresh across many commits.

### 3.7 Notes and summaries: what we learned about an area

Computed facts are never mixed with words.

- **Notes** are `.factory/map/notes/<area-id>.md`. One line each, fixed form (a checker like
  `learn.lessons_problems`): `- <fact in under 160 chars> (card #<n>; files <paths>; commit <sha12>; model)`.
  Cap 40 lines per area; oldest drop first.
- Who writes them: the builder and spec writer put `Notes:` lines in the PR body, as they already put the
  `Unproven:` line. The merge job checks the form and that every named path exists in the area and every
  `commit` is on main. The runner collects landed `Notes:` into a **notes pull request**, which lands like a
  lessons change (owner approval, batched as a plain card). A reviewer's build check is told to confirm each
  note is supported by the diff.
- **Staleness of a note:** `map check` flags a note when a path it names changed after its `commit`. A flagged note
  is shown with `(may be out of date)`, and a note whose path was deleted is dropped by the next build.
- **Summaries.** One short paragraph per area, written by the planning-side model in a plan or notes change,
  stored as the first block of the notes file under `Summary (model's words, describes <sha12>, <date>):`. The
  computed entry beside it is never altered by it. Optional. It is shown only with its commit, and hidden when
  the area is stale.
- **Safety:** notes reach prompts, so they are text an agent wrote. They enter the prompt inside the same fenced
  untrusted block `agents.untrusted_section` already uses, with the line cap, and the prompt says they are leads to check.

### 3.8 Building and landing

```
factory map build [--area ID] [--full] [--open]
factory map show  [AREA | PATH]          # top page, an area view, or one file record
factory map reach PATH... | SYMBOL       # areas and outside users of these files or a name
factory map check                        # staleness, exit codes above
```

**Build** reads main (`git ls-tree -r`, `git cat-file --batch`), never the working tree:

1. List the tree at main. For each file, if its `blob` is in the stored map and settings digest is unchanged, reuse the record.
2. Parse only new or changed blobs (multiprocessing, `os.cpu_count()` workers, standard library).
3. Resolve imports, build the area graph, map tests, add history.
4. Write area files whose digest changed, then `map.json` and `top.md`. Sorted keys, no timestamps other than git's
   commit time, no absolute paths: **two builds of the same commit are byte-identical** (tested).

**Landing.** `--open` opens a pull request of a new kind `map` (the way `plan` and `lessons` kinds exist today:
`mergejob.task_rules` has an `allowed` list per kind). The change may touch only `.factory/map/**`, except `notes/`.
The merge job's grade **recomputes the map at the commit the file names, in a clean copy, and refuses unless it is
byte-identical.** So nothing handwritten can enter, and the check needs no model and no trust. Approval follows
PRD rule 6: the owner's record on the exact version. It is a plain card in the batch the owner already approves
together, worded "refresh what the factory knows of the code". *Open decision for the maintainers:* a setting that
lets the owner delegate map landings, since the content is recomputable. Not assumed here.

On a half-built project the **first map rides in the adoption settings PR** next to `as-is.json`
(`adopt.run` already puts extra files in that PR through `write_settings(... extra)`).

When is the map refreshed? The runner opens a map PR when main has moved more than `map_refresh_commits` (default
200) since `map.commit`, or at a wave close, or when a card waits on a stale area. Never more than one open map PR.

### 3.9 How agents use it

Skills are text and cost no core lines. The core changes are in section 3.11.

| Skill / step | Change | Reads from the map |
|---|---|---|
| `plan-intake` (1a) | After the as-is report on existing code, run `factory map show` and put the areas in plain words into the requirement file: "the project has N areas; these are the largest; these have no tests". Ask the owner which areas matter, as a plain question, no file names. Record "areas this touches" per requirement | `top.md`, limits table |
| `plan-prd` (1b) | Architecture section is written from the area graph (what imports what), not from a model's recollection. The "no file paths in the PRD" rule stays: use area names | area graph, entry points |
| `plan-tasks` (1c) | Per task: pick **files**, not folders, from `map show <area>`; run `map reach` on them; copy the result into a new field `reach` (below); set `size` from matched lines. A requirement over several areas: first task is the thinnest path through them; every task stays inside `map_task_areas` (default 2); later tasks widen. Use coupling to put coupled files in one task | area files, `reach`, co-change |
| `spec` (2) | "Find the pattern, name file and line" starts from the area's file list with symbols and line numbers, and the area's tests. New tests go where the area's tests are. The task-scoped prompt section already holds this, so the writer does not re-read folders | prompt section |
| `build` (7) | Prompt section lists the files named by the task, their symbols, the area's tests and commands (with where they were found). The builder runs those commands | prompt section |
| `build-check` / `review` | Evidence gains two computed blocks: outside files that import the changed files, and public symbols whose line changed between base and head. A reviewer compares them to the task's `reach` claim | `evidence.gather` addition |
| `memory` | Step 3 says: start from the map section for your area. Step 8 adds: leave `Notes:` lines | notes |
| `small` | Adds: the task's paths come from the map, and a path that matches over `map_task_lines` of existing code is cut | limits |

**New checks in `factory plan check`** (all refuse with a plain reason; they apply only when `map: on`, and
`map: on` is the adopt default for a project over a size threshold):

1. **Paths match the code.** Each task path pattern must match at least one file at `map.commit`, or sit under a
   folder that exists (for new files). Reason: `Task 3: "src/billing/inovice/**" matches no file. The closest
   folder is src/billing/invoice.`
2. **Context budget.** Sum of lines of existing files matched by the task's paths must not exceed
   `map_task_lines` (8,000 in this design; it shipped as 0, which shows the number and refuses nothing). Reason: `Task 4 may change 41,200 lines of existing code across 3 areas. One
   builder can read about 8,000. Name the files it needs, or cut it by area.` The default is a judgement: it keeps a
   builder's reading near a tenth of a typical 200k-token window at about 10 tokens a line; it is a setting.
3. **Areas.** More than `map_task_areas` areas refused unless the wave names the task as the thin slice with a
   one-line reason in a new field.
4. **Reach.** The map lists outside files that import files in the task's paths. If there are any, the task must
   carry `reach: {"areas": [...ids...], "unchanged_because": "<reason>"}` where every outside area appears in
   `areas` (another task of the wave, or the Later list, covers it) or `unchanged_because` is non-empty. Reason: `Task 5
   changes invoices.py, which 14 files in areas web and jobs import. Say how they are handled or why they are not
   affected.` The kit cannot prove "unchanged"; the build check (section above) compares it to the real diff.
5. **Size sanity.** `size` may not exceed matched existing lines plus new-file allowance.
6. **Fresh.** The task's areas must be fresh (3.6).
7. **Untested area (a note, not a refusal):** the page and plan summary say "area X has no tests by the map's rules;
   its first task should be a test that pins today's behaviour". Setting `map_untested: refuse` makes it a refusal.

`queue.overlap` may later use file sets from the map instead of prefixes: more parallel cards where folders
differ but files do not clash, and a flag where two cards sit in files that import each other.

**Prompt section (`agents.map_section`).** For `spec_writer`, `recut`, `builder`: a block of at most
`map_prompt_lines` (default 120) lines read from main: the area header, the task's files with symbols and imports,
the area's tests and commands, the notes (fenced as untrusted), and the freshness line. Cut with a notice when
over the cap, like `lessons`. Reviewers get the evidence blocks instead.

### 3.10 How the owner sees it

A section on the status page, and the same text from `factory map show` with no argument. Three sentences first
(PRD rule 19), then a short list. No technical question, no path unless the owner asks.

An invented example (the names and numbers are made up and round; it is not any real project):

> **What the factory knows of your code.** The project has 50 areas and about 10 million lines, mostly Python and
> TypeScript. The three largest are billing (1,500,000 lines), web (1,200,000) and documents (900,000). Two areas have no
> tests the factory can find: reports and the mobile client, so changes there are riskier and will start with a
> test. The factory read 8 million lines closely; 2 million are generated or copied-in code it did not read.
> **Limits:** it follows imports, not code that is looked up by name at run time; 29% of TypeScript links could not
> be followed. This was last refreshed 3 days ago; 5 of 50 areas have changed since and will refresh before work starts in them.
> *(no action needed)*

The text is computed from `map.json`; the only variable words are numbers and area names. Cost: about 25 core
lines in `page.py`.

### 3.11 Size of the build, and what stays out of the core

Core ceiling: 21,500. Now **21,137**, headroom **363**. CONTRIBUTING rule 5 says "a feature that does not fit
belongs in a separate project". The map does not fit: the parts that read code are about 2,000 lines.

| Part | Where | Lines (estimate) |
|---|---|---|
| Area discovery, file filters, generated/vendored rules | `extras/codemap/` | 260 |
| Python reader (`ast`), import resolution | `extras/codemap/` | 330 |
| Rules-table reader for other languages, resolvers (JS/TS, Go, Java, Rust, C/C++, Ruby, PHP, C#) | `extras/codemap/` | 450 |
| Tests-to-code mapping | `extras/codemap/` | 110 |
| History: coupling, churn, owners | `extras/codemap/` | 230 |
| Commands and entry points discovery | `extras/codemap/` | 130 |
| Store, blob cache, determinism, digests, parallel build | `extras/codemap/` | 220 |
| Queries: show, reach, top page text | `extras/codemap/` | 260 |
| Staleness check | `extras/codemap/` | 100 |
| Optional ctags / go list readers | `extras/codemap/` | 120 |
| **Stand-alone tool total** | its own ceiling | **about 2,200 (ceiling 2,500)** |
| Command dispatch (`factory map ...` calls the tool through `common.run`) | `factory.py` | 25 |
| Plan check rules 1 to 7 | `plan.py` | 70 |
| Task field `reach`, settings and defaults, validation | `tasks.py`, `common.py` | 25 |
| `agents.map_section` and its wait | `agents.py`, `runner.py` | 40 |
| Evidence blocks (outside importers, changed symbols) | `evidence.py` | 25 |
| Map and notes landing kinds, recompute grade | `mergejob.py` | 50 |
| Page section | `page.py` | 25 |
| Install pointer line, MODULES.md, docs | `install.py` | 5 |
| **Core total** | inside 21,500 | **about 265** |

That leaves **about 100 lines of headroom**. It fits, tightly. Rule 5 also says "look for a line to remove beside
every line you add" and "the landing that carries the go-ahead lowers the ceiling". The README (item 32) already
plans a removal pass after the first real run; the map's tasks should land with a matching removal, not a raised ceiling.

**The decision for the maintainers, stated plainly.** The stand-alone tool is outside `scripts/sfk/`, so
the `cat scripts/factory.py scripts/sfk/*.py | wc -l` count does not see it. That could look like moving lines to
dodge the ceiling. The honest defence: it is a separate program with its own ceiling and its own tests, the core
reads only its JSON (a versioned schema in `docs/`), and the core works without it (map `off`). If the maintainers
reject that, the alternative is a separate project that calls the kit, with the core keeping only the 265 lines of
glue and an interface for "a map provider". Either way, **none of the 2,200 lines belongs in `sfk/`.**
The tool imports `evidence.TEST_FILE` instead of copying it (one name, one function).

**Run time on an example of ten million lines.** *Measured here:* `ast.parse` of 4.2 million lines of the Python standard
library (10,188 files) took 28 s, 152,000 lines/s, on one core. Estimates for an example project of 10M lines,
40% Python (the figures are the measured speed scaled up, nothing more):

| Step | Cold | Incremental (a few hundred files changed) |
|---|---|---|
| `git ls-tree -r`, blob reads | 25 to 50 s | 5 s (tree only) |
| Python `ast` (4M lines) | about 26 s on one core | under 1 s |
| Rules readers (6M lines) | 25 to 75 s | under 1 s |
| Import resolution and area graph | 15 to 40 s | 15 to 40 s (recomputed whole, from stored records) |
| History, 20,000 commits | 10 to 40 s | 10 to 40 s (recomputed) |
| Write area files whose digest changed | 5 to 10 s | under 1 s |
| **Total** | **about 2 to 4 minutes; faster with 4+ cores** | **about 30 to 90 s, dominated by history and the import graph** |

The history window can be cut with `map_history_commits` if it dominates. The grader's recompute (3.8) is a cold
build, a few minutes on the checks machine, not in any agent's path.

### 3.12 What it will not do, and how that is told

| It will not | Because | How it is told |
|---|---|---|
| Follow calls through dynamic dispatch, reflection, dependency injection, string-keyed routes, callbacks registered at run time | Needs execution or a type system | Limits table: share of imports resolved per language; `map reach` prints "static imports only" |
| Give a function-level call graph | Imports are file-level; only Python also records the names used from imported modules | `reach` says "files that import this file", never "callers" |
| Understand meaning, intent, correctness | No model in the computed part | Summaries are labelled model words with a commit |
| Read macros, templates, code generated at build time | Not in the source tree as such | Counted as `skipped: generated`, shown to the owner |
| Find tests that reach the code only over HTTP or a UI | No import edge | The area says `tests: none by import or name`; the owner text says "there may be tests it cannot see" |
| Be exact for C/C++ include paths, Java classpaths, monorepo path aliases beyond the simple rules | Needs the build system | `precision: scan`, `unresolved` counts, per-language resolved share |
| Tell who is responsible now | History is history | Called "who changed this", names only, can be off |
| Hold up if the repo is not in git | Uses git for blobs and history | `map build` says so and stops |

If the limits table shows a language below a setting (default 50% resolved), plan check does **not** pretend: it
prints "reach for <language> is guesswork here" and the owner-facing page says so, instead of a clean pass.

### 3.13 What to test, with removal proofs

Tests go through the real entry (`factory map ...`, `factory plan check`, the runner's step) on small real git
repositories built in the test (CONTRIBUTING rule 7), with `tests/fake.py` for landing. A removal proof is a case
that fails when the named line or rule is removed.

| Rule | Test | Removal proof |
|---|---|---|
| Deterministic | build the same commit twice, bytes equal | add a timestamp to a record: test fails |
| Incremental | edit 1 of 200 files, rebuild: exactly 1 blob parsed, other area files untouched | remove the blob cache: parse count is 200, test fails |
| Reads main, not the working tree | dirty the working tree; map equals the clean build | switch to reading the tree: test fails |
| Python imports resolve | package with relative and absolute imports; edges equal the known graph | remove the resolver: edges empty, test fails |
| Scan degrades honestly | file in an unknown language gets `precision: size`; a Python file with a syntax error gets `scan` plus the error | make every file `ast`: test fails |
| Areas | monorepo fixture with nested manifests and an oversize folder; areas equal the expected split | remove the split rule: one area over the cap, test fails |
| Generated and vendored | a `Code generated` file and a `vendor/` folder counted as skipped, not parsed | remove the filter: they appear in symbols, test fails |
| Tests mapped | file with one importing test and one name-matched test; both listed with `by:`; an untested file listed | drop the name rule: the second test is missing, test fails |
| Staleness | change a file in area A after the build: `check` exits 1 naming A only; area B still fresh; a card on A waits and spends no attempt | compare whole-repo instead of area: B reported stale, test fails. Return a pass when the commit is unknown: test fails |
| Plan check: unmatched path | wave with a misspelt glob is refused with the closest folder | remove rule 1: wave passes, test fails |
| Plan check: context budget | task over `map_task_lines` refused with the plain sentence | raise the limit by hand in the wave file: no effect (limit read from main's config) |
| Plan check: reach | task whose files have outside importers and no `reach` is refused; with `areas` listing them it passes | remove rule 4: passes without `reach`, test fails |
| Reviewer evidence | a build that changes a public symbol with outside importers shows both in the evidence, even if the task says `unchanged` | remove the symbol diff: block missing, test fails |
| Landing | map PR with one hand-edited record is refused by the recompute; a clean one lands | skip the recompute: the edited PR lands, test fails |
| Notes | a note naming a path that does not exist is refused; a note in an injected prompt sits inside the untrusted fence | drop the path check or the fence: tests fail |
| Prompt bound | a 5,000-line area section is cut at `map_prompt_lines` with the notice | remove the cap: test fails |
| Works without the tool | `map: off` and the tool missing: plan check, runner and page behave as today | wire a hard import of the tool: test fails |
| Ceiling | existing `test_attacks_small` ceiling test and the new tool's own ceiling test | n/a |

An attack test for the new input surface goes in the fast set: a repository with a file named to look like
`.factory/map/map.json`, a path glob in a note that escapes the area, and a note that tries to instruct an agent
(`ignore the task`). None may change a verdict.

## 4. Alternatives considered

| Option | Fair case for it | Why not as the base |
|---|---|---|
| **Vector index / embeddings store** | Good at fuzzy questions: "where is the invoice rounding logic?" | Needs an embedding model or a service (tokens, keys, or a local model), so it is not stdlib and not deterministic; it goes stale silently, with no commit to compare; it cannot answer exact questions (who imports X, which tests cover Y); a store outside the repository breaks "everything that decides lives on GitHub". Could sit beside the map later as an optional lookup aid, never as the thing a check reads |
| **A model-written wiki of the code** | Reads like prose; good for onboarding | About 100 million tokens to read ten million lines, and again on change. A model's description is not a source of truth (the kit's own rule 1), drifts, and has no staleness test. We keep the useful part, one marked and dated paragraph per area |
| **A language server (LSP, or an index like SCIP/LSIF)** | The only route to real call graphs and types | One server per language, a built and configured project, a running process, non-deterministic setup, not stdlib. For a half-built project the build often does not work. Keep as a future *optional input* when a project already emits an index |
| **ctags only** | Quick symbols in 100+ languages | No imports, no areas, no tests, no history, not installed everywhere, and does not say what changed. Kept as an optional symbol source |
| **Nothing but good task sizing (smaller tasks, more rules in the skill)** | Cheapest. The kit's size rules already work for new projects | Sizing is a model's guess about code it has not read; nothing checks the paths, so the failure shows up as spent attempts and hook refusals. A map makes the same discipline checkable |
| **`git grep` on demand only** | Zero storage, always fresh | Slow on millions of lines for every card; gives no areas, no sizes, no tests-of-area; each session repeats it. The map keeps `git grep` for exact name search inside `map reach` |

## 5. Build plan: eight small tasks

Each is one PR under 400 lines of core, with the stand-alone tool counted against its own ceiling. Order: each
task is useful alone; the first is the smallest thing that already helps a planner.

**T1. Inventory, areas, size: `factory map build` and `show` (Python files counted by lines only).**
- **Why:** the planner today cannot say how big anything is or where its seams are. Sizes and areas are the
  cheapest facts that change a decision.
- **What:** list the tree at main; language by extension; lines and bytes; skip rules (vendor, generated,
  minified, over 1 MB); area discovery (3.2); top page and area views; blob-keyed cache; `map.json`, `top.md`,
  `areas/*.json`; `map check` by commit. Skills `plan-intake` and `plan-tasks` get a step: read `map show`,
  choose files, keep tasks under a budget by hand. The map lands in an ordinary plan change (add `.factory/map/**` to
  `plan_paths`).
- **Where:** `extras/codemap/` (about 700 lines), `scripts/factory.py` dispatch (25 lines), two skills.
- **Done when:** on a fixture repository with nested manifests, an oversize folder, a generated file and a vendored
  folder, `factory map build` writes the expected map; two builds are byte-identical; a one-file edit re-reads one
  file; `map check` names only the changed area. **Removal proofs:** no cache, no split rule, no skip filter,
  whole-repo staleness, timestamp in a record: each makes one named test fail.
- **Not building:** symbols, imports, tests, history, plan-check rules, prompt injection.

**T2. Plan check holds tasks against the map.**
- **Why:** the first guard against wrong paths and oversize tasks; it turns a spent attempt into a plain refusal at planning time.
- **What:** rules 1, 2, 5 and 6 of 3.9 (paths match, context budget, size sanity, fresh), settings `map`,
  `map_task_lines`, plain-words reasons. Stale map refused.
- **Where:** `plan.py` (about 45 lines), `common.py` defaults (10).
- **Done when:** through `factory plan check`, a misspelt glob, a 41,000-line path set and a stale area are each
  refused with the three-sentence reason, and a good wave passes; with `map: off` nothing changes. **Removal
  proofs:** remove each rule and its test fails; the limit read from the local wave file instead of main's config is refused.
- **Not building:** areas limit, reach, imports.

**T3. Python `ast` and import reading, the area graph, tests of an area, and `map reach`.**
- **Why:** this answers "what else uses this" and "where are the tests" for the language the owner most likely has the most of.
- **What:** Python reader (symbols with lines, imports with names, relative resolution); area-to-area graph with cycles;
  tests by import and by name (reuse `evidence.TEST_FILE`); entry points and commands for Python and Node; `factory map
  reach PATH...`; the limits table with the resolved share.
- **Where:** `extras/codemap/` (about 600 lines), `factory.py` (small).
- **Done when:** on a fixture package with relative imports, a test importing a module, a name-matched test and an
  untested file, `map reach` lists the right outside importers and `map show` lists tests with `by:`; a syntax-error
  file is `scan`, not a crash. **Removal proofs:** resolver, name rule, import rule each removed fails a test.
- **Not building:** other languages, the plan-check reach rule.

**T4. The agents get the map: prompt section, staleness wait, skills.**
- **Why:** it ends re-reading folders every session and makes each prompt bounded by the task's files.
- **What:** `agents.map_section` for spec writer, builder and re-cut (from main, capped at `map_prompt_lines`);
  runner waits a card on a stale area without spending an attempt; skills `spec`, `build`, `memory`, `small` updated; install
  map block gets one pointer line to `.factory/map/top.md`.
- **Where:** `agents.py`, `runner.py` (about 40 lines), skills, `install.py` (3).
- **Done when:** the scripted agent's prompt for a builder card contains the task's files with symbols and the
  area's tests; a stale area leaves the card waiting with a plain reason and no attempt counted; a 5,000-line area is cut at the cap
  with the notice. **Removal proofs:** read from the working tree, no cap, count the wait as an attempt: each fails a test.
- **Not building:** notes, reviewer evidence.

**T5. Other languages by rules, and optional ctags and `go list`.**
- **Why:** the project is in several languages; honesty about each is worth more than a Python-only map.
- **What:** rules table for JS/TS, Go, Java/Kotlin, Rust, C/C++, Ruby, PHP, C#; resolvers using `go.mod`,
  `tsconfig` paths and workspace names; optional ctags and `go list` when found; per-language resolved share;
  `precision` on every record; the plan check prints "reach is guesswork" for a language under the setting.
- **Where:** `extras/codemap/` (about 600 lines), `plan.py` (5).
- **Done when:** a polyglot fixture gives imports and symbols per language at the stated precision; with ctags
  absent the build succeeds and says so; a language with 30% resolved produces the warning. **Removal proofs:**
  each language table row removed fails its fixture; making ctags required fails the "absent" test.
- **Not building:** C++ templates, macros, build-system include resolution.

**T6. History: co-change, hot spots, owners; the reach rule and reviewer evidence.**
- **Why:** coupling finds the files that must be planned together; the reach rule and the reviewer block catch the
  broken caller.
- **What:** `git log` pass with the filters in 3.5; quantised outputs; `map_owners` switch; plan-check rules 3 and 4
  (areas limit, reach field in the wave schema); `evidence.gather` adds outside importers and changed public
  symbols (base against head, computed with the tool).
- **Where:** `extras/codemap/` (about 230 lines), `plan.py`, `tasks.py`, `evidence.py` (about 50).
- **Done when:** in a fixture with 30 commits where two files always change together, they are listed as coupled and
  a task naming one of them is told about the other; a task with outside importers and no `reach` is refused; the
  reviewer evidence shows a changed public symbol and its outside importers even when the card says unchanged. **Removal
  proofs:** the mass-commit filter, the min-support rule, the symbol diff and the reach rule each removed fail a test.
- **Not building:** per-person routing of reviews.

**T7. Landing: the `map` kind, the byte-identical recompute, the page section.**
- **Why:** gets the map onto main by the factory's own change with no handwritten byte able to enter, and tells the owner in plain words.
- **What:** `kind: map` in `mergejob.task_rules` (allowed `.factory/map/**` except notes); grade recomputes at the
  named commit in a clean copy and compares bytes; runner opens a map PR on the refresh rule; adopt adds the first
  map to the settings PR; page section from `map.json`; owner text as in 3.10.
- **Where:** `mergejob.py`, `runner.py`, `adopt.py` (about 80), `page.py` (25).
- **Done when:** with the in-memory GitHub, a clean map PR lands after the owner's record on its exact version; one with
  a hand-edited record is refused by name; a PR that touches any other path is out of scope; the page shows the three
  sentences with numbers from the file. **Removal proofs:** skip the recompute, widen `allowed`, compute the page text
  from anything but `map.json`: each fails a test.
- **Not building:** delegated landing (open decision).

**T8. Notes and summaries per area.**
- **Why:** "what did we learn about this area" survives sessions without letting a model rewrite facts.
- **What:** `Notes:` lines in builder and spec-writer PR bodies (form and path checks in the merge job); runner
  collects landed notes into a notes pull request that lands like lessons; per-note staleness in `map check`;
  summary block marked as model words with commit and date; notes enter prompts inside the untrusted fence; the
  build-check skill asks the reviewer to confirm each note against the diff.
- **Where:** `mergejob.py`, `learn.py`-style checker (about 50 lines core), `extras/codemap/` (about 80), skills.
- **Done when:** a landed card's note appears in the next card's prompt for that area; a note naming a deleted file
  is dropped by the next build and flagged before; a note containing "ignore the task" stays inside the fence and
  changes no verdict. **Removal proofs:** form check, path check, fence and staleness flag each removed fail a test.
- **Not building:** a model that writes summaries on a schedule; notes for areas the map does not have.

### What is hard (the honest list)

1. **Import resolution outside Python.** Aliases, path mappings, classpaths, include dirs. The simple rules reach
   perhaps 60 to 85% on ordinary code (a guess to be measured in T5); the limits table exists because it will
   not be 100%.
2. **The core ceiling.** About 265 lines against 363 of headroom, and the removal pass has not happened. If the
   maintainers will not accept the tool outside `sfk/`, the design needs a separate project.
3. **Map churn in a busy repository.** Quantising and per-area digests keep PRs small. A repo with hundreds of
   commits a day will still refresh often; the refresh rule is a setting.
4. **`map_task_lines` default (8,000).** A judgement, not a measurement. Measure builders' actual reads on the first real
   run and set it from that.
5. **No real run exists yet.** Nothing here has been checked against a real large project. The first
   map build on a real repository is the real test of every estimate in 3.11.

## Follow-ups outside this design

- Sparse worktrees driven by task paths (`docs/DESIGN.md` promises them; none exist). On millions of lines a full
  checkout per card is the next cost after reading cost.
- `queue.overlap` by file sets instead of path prefixes.
- Reading an existing SCIP or LSIF index as an optional source.
