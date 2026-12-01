# codemap: the reader's interface

For the kit's use of the map (the plan check, agents' prompts, the page). Version 1; a change to this file is told to
whoever reads it. Standard library only, Python 3.9+. The core reaches the package through one module,
`scripts/sfk/codemap.py`; everything else imports `codemap` (the folder `scripts/codemap/`, on the import path because
`scripts/` is) and nothing but this file's names.

The seam inside it: readers turn one file into names, imports and kind (`scripts/readers/`, a package beside the map); the
map assembles, stores, queries and renders. The map imports the readers, never the reverse.

## What the map is

The promise, exactly: the same commit, the same reader version (`reader`) and the same Python minor version
(`python`) give the same bytes. Another Python's parser may accept other files, so a record made under another minor
is never reused. Nothing is measured from the wall clock.

A pure function of ONE commit: the same commit gives the same bytes, with no timestamp, no absolute path, sorted
everywhere. It is read from git's objects (`git ls-tree`, `git cat-file --batch`), never from the working tree, and
never lands: it is kept in the project's own ignored folder, `<root>/.factory/state/map/<first 12 of the commit>/`:

| File | What |
|---|---|
| `map.json` | level 1, the project |
| `areas/<area id>.json` | level 2, one area and all its file records (level 3) |
| `index.tsv` | `path<TAB>lines<TAB>area id<TAB>skipped<TAB>bytes` for every file, vendored ones too (area `-`), sorted (lines `-` and a reason such as `generated` for a file not counted; its size is kept); for glob questions without opening areas |
| `edges.tsv` | `importer<TAB>imported file` for every resolved import, sorted; `passes.txt`: files that only pass names on (a package `__init__` that re-exports) |
| `top.md` | the owner's text (three sentences with numbers, then a table), generated from `map.json` |

The cache (`.factory/state/map/cache.sqlite3`) is keyed by each file's git blob id: an unchanged file is never read
again. The last three builds are kept. Nothing here is read by a verdict except through the functions below.

## Functions (all in `codemap`)

Every function takes `root` (the project, a path) and raises `codemap.MapError` (a plain-words message) on a
problem: not a git repository, a commit that does not exist.

| Function | Returns |
|---|---|
| `resolve_commit(root, rev=None)` | the full 40-hex commit: `rev` if given, else `origin/main`, else `main`, else `HEAD` |
| `build(root, rev=None)` | `{'commit', 'folder', 'files', 'read', 'reused', 'seconds'}`: writes the map for that commit. `read` is how many files were opened, `reused` how many came from the cache (these two are NOT in the map, so two builds stay identical) |
| `ensure(root, rev=None)` | the commit; builds only if no map for it is kept |
| `top(root, commit)` | level 1 (below). None when no map is kept for that commit |
| `area(root, commit, area_id)` | level 2, or None |
| `file_record(root, commit, path)` | level 3 record for one path, or None |
| `matching(root, commit, patterns)` | for task paths, see below |
| `reach(root, commit, paths)` | who uses these files, see below |
| `owner_text(root, commit)` | the contents of `top.md` |

`matching(patterns)`: a pattern is a path; `*` is any characters inside one name, `**` any number of folders, a path
with no wildcard names a file or a whole folder. Returns
`{'lines': n, 'files': n, 'areas': [ids], 'by_pattern': {p: {'files': n, 'lines': n}}, 'unmatched': [p...],
'closest': {p: 'nearest existing folder'}, 'skipped_files': n, 'skipped_lines': n, 'skipped_estimated': bool}`.
`lines` is files the map read; a matched file it left out (vendored, generated, minified, oversize) counts in
`skipped_files` and `skipped_lines` at full size: its real lines where they were counted, else its bytes // 40, and
then `skipped_estimated` is true. `files` includes them. A matched file may be in no area (vendored).

`reach(paths)`: `{'paths', 'areas': [ids of the paths], 'importers': [{'path', 'area', 'via'?}] (the first 20 by path),
'importers_total': n, 'cut': bool, 'outside': {area id: n}, 'tests': [{'path', 'by': 'import'|'name'}],
'cannot_tell': [paths], 'languages': {lang: share of internal imports resolved}, 'how': words}`. An importer that
reaches a path through a file that only passes names on (a re-export) is listed once, with `via` that file (one hop).
`cannot_tell` names the paths whose language is only counted or whose share resolved is under 50%: for them "no
importer found" means nothing. `how` says in words: static imports only, files that import these, never callers,
and that reach lowers risk and proves nothing; show it.

The command line is `factory map build [--commit REV]`, `factory map show [AREA|PATH]`, `factory map lines PATH...` (what task
paths cover, through `matching`), `factory map reach PATH...` (from the Python task on), `factory map check`, all through `codemap.cli.main(argv, root)`.

## The three levels (one example of each, abridged)

**Level 1, `map.json`** (small: areas are one line each; `area_rule` is `build files`, or `top-level folders` when a project had more than 300 areas and was grouped instead; a build file under a test, fixture or example folder makes no area):

```json
{"format": 1, "commit": "3f2a...40 hex", "reader": "1", "python": "3.12", "area_rule": "build files",
 "totals": {"files": 9120, "lines": 1708000, "bytes": 61000000,
            "languages": {"Python": {"files": 3000, "lines": 700000, "bytes": 24000000, "how": {"parser": 3000}},
                          "TypeScript": {"files": 2100, "lines": 600000, "bytes": 20000000, "how": {"rules": 1900, "size": 200}},
                          "SQL": {"files": 12, "lines": 900, "bytes": 30000, "how": {"size": 12}}}},
 "skipped": {"vendored": {"files": 4100, "bytes": 90000000, "lines": null},
             "generated": {"files": 12, "bytes": 800000, "lines": 21000},
             "minified": {...}, "oversize": {...}, "binary": {...}},
 "areas": [{"id": "services__billing", "root": "services/billing", "files": 140, "lines": 142000,
            "languages": {"Python": 140000}, "test_files": 3, "untested_files": 90, "too_big_files": 2,
            "oversize": false}],
 "graph": {"edges": [{"from": "web", "to": "services__billing", "imports": 212}], "cycles": [["a", "b"]]},
 "limits": {"imports": {"Python": {"resolved": 8100, "unresolved": 900, "external": 4000, "internal": 9000,
                                    "share": 0.9, "trust": "ok"}},
            "size_only": ["SQL"], "tools": {"ctags": "Universal Ctags 6.1.0", "skipped": null}},
 "history": {"used": true, "commits": 5200, "days": 365, "mass_skipped": 12, "pairs_dropped": 0,
             "shallow": false, "reason": null},
 "hot": [{"path": "services/billing/ledger.py", "lines": 4100, "changes": 61, "level": "high"}],
 "too_big": {"limit": 1500, "count": 37, "worst": [{"path": "...", "lines": 9000}]}}
```

`share` is resolved / (resolved + unresolved): libraries (`external`) are not in the base. `trust` is `cannot tell` under 50%.
`how` (per language: the number of files read each way) says how the files were read, and the page never says more: `parser` (the language's own parser), `rules`
(a table of rules, shown with the share of imports resolved), `size` (counted, not read). `tools.ctags` names the optional tool that was used (Universal Ctags only, on the machine's path; its output is cached keyed by its
version), or null; `tools.skipped` says why it was dropped (took too long). A file whose names came from it has `"source": "ctags"`.
The same commit and reader on a machine with a different tool version may differ: the version is in the map.

**Level 2, `areas/services__billing.json`**:

```json
{"id": "services__billing", "root": "services/billing", "commit": "3f2a...",
 "files": [ ...level 3 records, sorted by path... ],
 "tests": [{"path": "tests/test_ledger.py", "by": "import", "for": ["services/billing/ledger.py"]},
           {"path": "services/billing/ledger_test.go", "by": "name", "for": [...]}],
 "untested": ["services/billing/legacy.py"],  # code files of 5+ lines with no test found, re-export files left out
 "imports_out": [{"area": "core", "imports": 41, "files": [["services/billing/ledger.py", "core/money.py"]]}],
 "imports_in": [{"area": "web", "imports": 212, "files": [[...]]}],
 "co_change": [{"a": "services/billing/ledger.py", "b": "services/billing/rates.py", "times": 14, "share": 0.7}],
 "hot": [{"path": "...", "lines": 4100, "changes": 61, "level": "high"}],
 "too_big": ["services/billing/ledger.py"]}
```

`files` of `imports_out`/`imports_in` are 10 of the file pairs (sorted), not all. An area also has `test_files`, `untested_files`, `code_files`, `has_tests` in its one-line row of level 1.

**Level 3, one file record**:

```json
{"path": "services/billing/ledger.py", "lang": "Python", "lines": 4100, "bytes": 150000, "blob": "9b1c...",
 "how": "parser",
 "symbols": [{"name": "post_entry", "kind": "function", "line": 41}],
 "imports": [{"to": "core/money.py", "kind": "file", "line": 3, "names": ["Money"]},
             {"to": "decimal", "kind": "external", "line": 1},
             {"to": "x.y", "kind": "unresolved", "line": 9}],
 "test_for": [], "passes": true, "co_change": [{"path": "services/billing/rates.py", "times": 14, "share": 0.7}], "flags": ["too_big"], "error": "SyntaxError: line 7"}
```

A skipped file has `"skipped": "vendored"|"generated"|"minified"|"oversize"|"binary"|"link"|"submodule"` and no symbols or imports.
`error` appears only when the Python parser failed on this file (the rules reader was used then: `how` is `rules`). `passes` marks a file that only re-exports. `source: "ctags"` appears on a record whose names a tool gave.

## Rules this interface keeps

- Rules readers of the C-like languages read text in one pass, strings and comments apart. A rule reader cannot parse, so what a block comment covers is read again for imports and an import found there is kept: a commented-out import, or one written as an example inside a template string, gives an edge too many; a real import is never lost because a quote or a regular expression looked like the start of a comment. A tsconfig the map cannot read (or whose `extends` it cannot follow) is listed in `limits.unread_configs`; the names imported under its folder are `unresolved`, not `external`, and reach there says it cannot tell. A package with more files than one import follows is listed in `limits.cut_dirs` and reach in it says it cannot tell.
- A TypeScript or JavaScript file that exports nothing of its own and only passes names on (`export { A } from './A'`, `export * from './B'`) is a barrel: `passes` is set, and reach follows an importer of it to the files it passes on, saying `through <barrel>`; barrels that pass on barrels are followed up to six deep, and beyond that reach says it cannot tell. Interfaces, type aliases, enums and namespaces are recorded as names. A declaration file (`.d.ts`) is a module; a doubled slash in an import path is one slash. A test name pairs with a file by name only when the test is beside it, or its own folders (test folders left out) are all of the file's folders from the root or all of its last ones; one folder in common is no mirror. The project's own `python_files` setting (pytest.ini, tox.ini, setup.cfg, pyproject.toml) says which Python file names are tests under its folder.
- A kind of file the kit has no name for (an extension its table lacks) is not data: `classes` calls it `unknown`, the plan check asks nothing of it that it does not ask of source (no `regenerates`), and the map says nothing it cannot know. Grammars (`.g4`), protocol files (`.proto`) and GraphQL schemas are source in the language table.
- Scala (`scala.py`; languages `Scala`, `Scala worksheet` for `.sc`, `sbt` for `.sbt`) is read by its own rules and its imports are followed by (package, declared name): a record also keeps `pkg`, `vis` (the packages a file sees without an import), `decl` ([package, name] it declares at its top level) and `uses` (the capitalised names it uses), which the resolver needs and the files' records in an area do not repeat. Symbols are named inside their file (`Outer.member`; `kind` is class, trait, object, enum, case, type, def, val, var or given); private and local definitions are not listed. An import that two files could answer is `unresolved` unless exactly one is in the importer's own build module. Not read: macros, implicits and givens by type, inherited or exported members, type-level references, names built at run time, names in strings or comments.
- sbt: `build.sbt` (and `project/Build.scala`) is a manifest and a workspace file: `project in file("x")`, `Project("n", file("x"))` and `lazy val x = project` (folder `x`) make area roots; a `project` folder with `.sbt` files or `build.properties` beside a build.sbt is an area. Scala tests are found by place, by name and by import (`readers.testfiles`: `by_place`, `NAMED`, `uses_framework`). A Jupyter notebook (`readers/notebook.py`) keeps `lines` (its cells), `code_lines`, `doc_lines` and `kernel`; the totals count its code cells as code in the kernel's language and the rest as Markdown; the index row's line count is its code cells. `reader` is `'3'`.
- `find(root, commit, words, limit=50)` (`mapquery/find.py`; `factory map find WORD... [--commit REV] [--limit N]`) returns `{'words', 'commit', 'cut', 'cut_reason' ('', 'hits', 'size' or 'time'), 'total', 'hits': [{'kind': 'name'|'path'|'text', 'path', 'line' (zero for a path hit), 'text' (one line, no control character, at most 200 characters), 'score'}]}`: names first, then paths, then text, each by score, then path, then line; a hit has all the words, case ignored, as plain text. The text comes from `git grep -F -i -I -n` over the commit's objects, bounded; `names.tsv` in the map folder holds the names. The command's first line says how many hits and whether the text search was complete or cut.
- `classes(root, commit, patterns, limit=20)` (`mapquery/classes.py`) returns `{'files': [{'path', 'class', 'lines'}] (the first `limit` by path), 'total', 'cut', 'largest': {'path', 'lines'} or None}` for the files task paths name; `class` is `generated`, `data`, `lock`, `vendored`, `code` or `doc`.
- A language read by `size` only has no symbols and no imports; absence of an import is not "no one uses it".
- Nothing is executed from the project; a file over the size limit (1 MB) is counted by its size and not opened.
- The owner's text never names a path unless asked; it says how much could not be read.

## Added by the first task (M1), for the page and the plan check

- Areas have `merged` (the folders a `(small)` area holds) when two or more tiny siblings were joined; `root` is the
  folder the area is named for. Area ids are not stable keys: anything kept about code is keyed by file path and commit. An area over the size caps that cannot be split has `"oversize": true`.
- `matching` counts only files read; `skipped` in its result is how many of the matched files were left out.
- The core's entry is `sfk.codemap.run(root, argv)` (argv = what follows `factory map`); it returns an exit code.

## Added by the history task (M6a)

History is read from git only (`git rev-list`, `git log --no-walk`), with every window anchored to the mapped commit's own
committer date (365 days before it) and to at most 20,000 commits, never the clock. Per-commit file lists are cached by
commit, so a rebuild asks git only for the new ones. No rename detection. A commit touching more than 40 files is counted
in `history.mass_skipped` and never paired. A pair is kept when it changed together at least 5 times and in at least 30%
of the rarer file's commits, at most 5 partners per file (`co_change` on the file record, `co_change` pairs in the area
file). `hot` ranks counted files by changes x lines (top 10 per area and for the project; `level` is high for the top
tenth, med to the top two fifths, else low). `too_big` lists files over 1,500 lines (`flags: ["too_big"]` on the file
record). `history.shallow` is true when the project copy is shallow: the map then says how few commits it has. When git
takes more than 90 seconds, or fails, `history.used` is false with a `reason` and `hot` and every `co_change` are empty:
history is skipped, never a hang. `history.pairs_dropped` says how many pair counts a memory ceiling (2,000,000 pairs)
dropped. The build's own result (not the map) has `history.new`, how many commits were new to the cache.

## Fixes after the first review

- File names in `index.tsv`, `edges.tsv` and `passes.txt` are written escaped (backslash escapes: `\n`, `\t`, `\\`, `\xNN`,
  `\udcNN` for bytes that are not text), so any name git allows round-trips; read these files only through the functions.
  Two names that differ only in bytes that are not text stay two names. Printing never fails on such a name (`?`).
- `ensure` and `check` treat a kept map as kept only when its `commit`, `reader` and `python` are this reader's.
- Task paths in `matching` are matched without backtracking (work: the pattern's names times the path's); `**` crosses
  folders, `*` and `?` stay inside one name.
- A project that tracks files under `.factory/state` in git is refused (`MapError`): the map and its cache are never
  read from or written into what the project supplies.
- `ctags` is looked up on the path but a program inside the project (or the main checkout) is passed over, never run.
- `limits.imports[lang].trust` is `cannot tell` under 50% resolved; `reach` then puts the paths in `cannot_tell`.

## Fixes after the first review of the map and `reach` by pattern

- `reach(paths)` reads each path as `matching` does: a folder is everything under it, `*` stays inside one folder name, `**`
  crosses folders (counted files only: a skipped file is nowhere). `paths` in the result is the files they expanded to;
  `unmatched` lists patterns that matched no file, and those also appear in `cannot_tell` (no information). `factory map reach`
  takes the same patterns.
- `ensure(root, head_sha)` works for any commit in the repository (a pull request's head once fetched); it reads only the
  commits and files the cache has not seen, so it is incremental. Only the newest three maps are kept on disk.
- The cache keeps its per-commit history lists when many commits outnumber the files (only file records are trimmed by
  the rule "far more than the tree"; history rows by their own window).
- The commit log is read with NUL separators, so a file name that looks like a commit line cannot split a commit.
  `history.pairs_dropped` reaches the owner's text ("which files change together is only partly known").

## Changes for the large-project study (D1 to D6)

- **Tree, not a cap (D1).** There is no cap on areas and the size split is never dropped (`area_rule` is gone from map.json). Sizes
  count code only. map.json has `groups`: [{name, areas, files, lines, code_lines}], one per top-level folder (`root` for loose files
  and `(small)` joins), which is what the owner text and `map show` list (at most 30 rows); `map show GROUP` opens a group into its
  areas. An area that cannot be split below the limit has `oversize: true` and the owner text says so.
- **Code, documents and data apart (D2).** `totals` has `code_lines`, `doc_lines`, `data_lines` (and `lines`, all of them); an area
  row has `code_lines`. The first sentence counts code and gives documents and data as a second number; "largest" means by code.
- **Copies counted once, generated and lock files found (D3).** A counted file of 10+ lines with the same content as an earlier path is
  `copy_of` that path: a stub `{path, lang, bytes, blob, lines, copy_of}` (no names or tests: its original has them; its imports are read where it stands, since relative ones differ beside other files) that is in no
  total; map.json `copies` {files, lines, bytes}. `matching()` counts each distinct content once among the files a task names: a copy named alone counts in full (a builder
  told to change it reads it), a copy named beside its original counts once. The index has a seventh column, the original's path.
  `reach` of a copy's path lists who imports that very path and says it is a copy of the original (`copies` {path: original}), and
  does not call it `cannot_tell`. Lock
  files are language `Lock file`, kind data. A comment in its first five lines that says the file was generated, near the start of the comment
  ("Generated by <a tool>", "auto-generated", "@generated", "Code generated"), makes a file `skipped: generated`; "do not edit" alone and
  "generated by hand" do not: people write them by hand.
- **Imports (D4).** `./x.js` finds `x.ts`; every import on a line is read.
- **Tests (D5).** A file is a test if it is named as one (`test_x.py`, `x_test.go`, `x.spec.ts`, `XTest.java`), or sits in a test folder AND
  imports a test framework. A file in a test folder that says nothing is not a test and not code under test. Area row `has_tests` is
  `true`, `false` or `"cannot tell"` (no test found, but files in test folders could not be judged); treat `"cannot tell"` as unknown.
- **Quiet and tidy (D6).** The parser's warnings about a project's files are not shown. `factory map build` of a commit already kept does
  nothing unless `--again`. The map folder holds a `.gitignore` of its own (`*`), so it never shows as a change.

## Area ids, text safety, `code_lines` (second review)

- An area id is its folder with `/` as `__` and every character outside `[A-Za-z0-9_.()~-]` (a space, a tab, a new line, bytes that
  are not text, `%`) written `%xx` (`%uXXXX` above 255): `my app` is `my%20app`. `area()` takes that id; `factory map show` takes the
  folder as a person writes it. `areas/<id>.json` holds the real folder in `root`. Names inside file contents stay raw JSON.
- Nothing the map writes for a person (`top.md`, `show`, `lines`, `reach`) holds a raw control character: they are shown as `\xNN`.
- `matching()` gives `code_lines`: the lines of matched files read and of language kind code (not documents, data, lock files);
  `lines` stays all read lines. The index has a sixth column, the file's kind (`code`, `doc`, `data`, empty if not read).
- `matching()` and `reach()` read the index and edges once per process while the map is unchanged: many questions cost one read.
- A pattern ending in `**` needs at least one name under it (`src/**` does not match a file called `src`); the shared table of
  cases for every matcher is tests/glob_cases.py.

## After the second measurement on a large project, and what the build needs

- `map show NAME`: a top-level part opens with or without a trailing slash (its areas, largest first; a part that is one area opens
  that area); an area with the same name as a part is reached with `--area NAME`. A copy is shown as a copy (never an error).
- Every area goes through the same size check, the files directly in a folder that also has subfolders too; one that cannot be split
  is `oversize` and counted in the owner's text. Folders are joined into `(small)`/`(small-2)` and `(copies)`/`(copies-2)` areas only
  up to the limits (60,000 lines of code, 400 files).
- The owner's text names areas, never a file: "Files of code too large to read at once ... the largest, N lines, is in AREA", and
  "Changed most in the last year ...: AREAS". Files of code only are counted too large (a file over the limit with no generated marker
  is flagged `too_big` and named by its area); `map.json` `too_big.worst` and `hot` keep file paths and an `area` for each.
- `map build` says in its first line which commit it mapped and why, and when this copy has another commit checked out it says so.
- What the build needs (measured on a large private project): a cold build takes seconds, not minutes; a rebuild with
  nothing changed is skipped; one changed file costs a few seconds; memory is the parent plus up to 8 worker processes,
  each a small part of the whole; disk is the map folder and the cache (about the size of the records); one git process
  lists the tree and one more per worker reads the files; history is one `git log`, cached per commit. Nothing else is
  installed or run.

## `main` by any name, `skipped_code_lines`

- The command line maps the project's main branch as the kit's setting `main` names it (`refs/remotes/origin/<main>`, else the local
  branch, else HEAD); `sfk.codemap.run(root, argv, main)` passes it. The functions (`ensure`, `build`, `resolve_commit`) take an
  explicit commit or ref as before and know nothing of settings.
- `matching()` has `skipped_code_lines`: the part of `skipped_lines` (real lines, or bytes // 40 as an estimate: `skipped_estimated`)
  that is of language kind code. Skipped documents and data are not code. `code_lines` is read code only.
- Copies areas are ordered by their number (`(copies-2)` before `(copies-10)`).

## `commands` is not built

An area has no `commands` (its own test and run commands): the reader never computed them, and a command read from a project's files
is the most dangerous text a prompt can carry. It is out of the area record and out of anything the reader writes. The map's
`reader` version is now 2 (the index gained a column); a map made by version 1 is made again.

## `reach(root, commit, paths, most=20)`

`most` is how many importers are listed (20 unless given); `most=None` lists all of them and `cut` is then false. `importers_total`
is exact either way. Through the kit's seam: `ask(root, ref, 'reach', paths, None)`. On the command line: `factory map reach PATH --all`.
