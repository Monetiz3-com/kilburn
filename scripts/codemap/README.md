# codemap: the code reader

A package of its own, beside the core, that computes a map of a project's code: its areas, sizes, who imports what, which
tests cover which files, and which files change together. The kit reaches it through one small module,
`scripts/sfk/codemap.py`; people reach it with `factory map build | show | lines | reach | check`. The interface (the functions
and the three levels of the map, each with an example) is [INTERFACE.md](INTERFACE.md); this page is for someone who changes it.

## What it promises

- **The map is a pure function of one commit.** The same commit, the same reader version (`store.READER`) and the same Python
  minor version give the same bytes: no clock, no absolute path, sorted output. It is read from git's objects, never the
  working tree, and kept in `.factory/state/map/<commit>/`, which is never landed.
- **It says how it read each file** (`parser`, `rules` or `size`) and what share of the project's own imports it could follow.
  It never claims more than it counted.
- **It runs nothing from the project** and follows no link out of the tree. A hostile project may not crash it, hang it or fill
  its memory: a file over 1 MB is counted by size and never opened, a line is read up to 2,000 characters, git gets a time
  ceiling, and a name with a new line or bytes that are not text is escaped.

## What it imports from the kit

Standard library only, Python 3.9. From the kit it takes exactly two modules and four names, so there is one rule for each
thing: `sfk.common` (`says_generated`, `LOCK_FILES`, `generated_or_copied`) and `sfk.evidence` (`test_kind`). Nothing in the
kit imports the package except `scripts/sfk/codemap.py`.

## Running its tests

```
python3 -m unittest discover -s tests -p test_codemap.py       # this package: about 35 seconds
python3 tests/fast.py                                           # everything, before a push (use tests/push.py to push)
```

The tests build real git repositories in a temporary folder and run `factory map ...` on them (`tests/codemap_helpers.py`); a
rule is held by a test that fails when its line is removed. `tests/glob_cases.py` is the table of task-path cases every glob
matcher of the kit is held to.

## Adding a language

1. **Name it.** Add its extensions to the table at the top of `readers/langs.py` with its kind: `code`, `doc` or `data`.
2. **Read it.** Add a row to `RULES` in `readers/rules.py`: the comment style, a few patterns for public names, one pattern for an
   import and a function that turns a match into `{mod, level, names, line}`. A language with no row is only counted (`size`),
   and the map says so.
3. **Resolve its imports.** Add a class to `resolve.py` (see `Go` or `JavaScript`): given a file and one raw import it answers
   which project file it names, or `external` (a library) or `unresolved` (the project's own name that no file matched), and
   list it in `make`. Without one the language has no imports and no share.
4. **Test it.** Add a file of that language to `polyglot()` in `tests/test_codemap.py` and the imports it should resolve.

## Layout

`gitio` (git, one process for many objects) · `builder` (the file list, the cache, the build) · `readers` (a package beside this one: `analyse`, `pyread`,
`rules`, `langs`, `testfiles`: one file's content) · `resolve`, `testmap` (imports, tests) · `areas` (the areas) · `assemble` (the map) · `history`
(co-change, hot spots) · `query`, `render`, `cli` (answers and words) · `store` (the cache folder) · `tools` (optional `ctags`).

## Its size

The package has its own ceiling, 2,700 lines, stated once as the `codemap` decision line of rule 5 in `CONTRIBUTING.md` and
held by `tests/test_ceilings.py`. It may only fall. The core's ceiling does not count it.
