# When the project is too large to read

> **Kilburn**: From functional spec to finished software, built and checked by two AI models.

An agent reads what fits in its context, and on a project too large to read whole it guesses about the code it cannot
see: it breaks a caller it never saw, or writes a second copy of something that already exists. Kilburn answers with a
code map, a record of the project's areas, files, names, imports and tests that a program reads from one commit. The
agents that write and build a task are given the part of the map it touches, and the plan check uses the map to refuse a
task that names files that do not exist or covers more code than one builder can read. This page explains how the map is
built and used, and what was measured, for an engineer who wants to know how it works; to bring a project you already
have, start with [bringing an existing project](EXISTING-PROJECTS.md), which says what to do day by day.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

An *area* is one part of the project's code, found by rules (see "What it holds"). The other words used here (card,
task, spec) are in the [glossary](HOW-IT-WORKS.md#glossary).

## The code map, in short

The kit reads the project's code with a program, not a model, and writes down what it finds: the parts of the
project, the files in each part, what each file defines, what it imports, which tests cover it and how often it
changes. That record is the code map. Agents are given the slice of it that their task touches; the plan check uses it
to refuse a task that names files that do not exist or that is too wide for one builder; the reviewer of a build is
shown who else imports the files the build changed (the map calls that a file's *reach*: `factory map reach FILE`
lists it).

- **It is computed, never written by hand.** The same commit gives the same map, byte for byte, with no time or path
  in it.
- **It is read from one commit, not from the folder on disk.** What an agent has changed but not committed does not
  reach the map.
- **It never lands.** The map is kept in the project's own folder `.factory/state/map/`, one folder per commit, the
  newest three kept. It is never committed, and the reader refuses to work if git tracks
  anything there, so a project cannot feed it a map of its own. The folder holds an ignore file of its own, so it never
  shows as a change.
- **It is cheap to keep current.** Each file is cached by its content, so a new commit re-reads only the files that
  changed.
- **It runs nothing from the project.** Files are read as text; a program inside the project is never run.
- **It is on once there is code to read.** The setting `map` is `auto` by default: on for a project the kit adopted,
  and for a new one as soon as `main` holds source code in a language the map reads (a README, a Dockerfile or shell
  scripts alone do not count), so later waves are held against what earlier ones built.

## What it holds

Three levels, so that nobody has to read the whole of it:

1. **The project.** Its parts (areas), how many files and lines each has, which languages, which areas import which,
   the files changed most often, and the files too long to read in one go. `factory map show` prints it as a few
   sentences with numbers, then a table.
2. **An area.** Its files, its tests and which files they cover, the files with no test found, what it imports from
   other areas and what imports it, and the files that tend to change together
   (`factory map show <area>`). An area is named by its folder: `factory map show` takes the path with slashes
   (`web/src/explore`) or the id the map prints, the same path with `__` for each slash
   (`web__src__explore`).
3. **A file.** Its size, the names it defines with their lines, and what it imports.

An area is found by rules, not by a model: a folder with its own build file (a `pyproject.toml`, a `package.json`, a
`go.mod`...) is an area, and the folders a workspace file names are areas too. An area too large is split by its
subfolders; very small neighbours are joined. A project with hundreds of areas is shown
as a few dozen top-level parts, each opening into its areas, and an area that cannot be split small enough says it is
too large.

Code, documents and data are counted apart: the summary counts lines of code first and gives documents and data as a
second number, and the largest areas are the largest by code. A file that is an exact copy of
another is counted once and says whose copy it is.

Files nobody wrote by hand are counted but not read: vendored code, generated files (a generated folder, or a file whose
header says so), lock files, minified files, very large files and binaries. A task that names one still counts it at its
full size.

## How each language is read

- **Python** is read by Python's own parser.
- **JavaScript, TypeScript, Go, Java, Kotlin, Rust, C, C++, C#, Ruby, PHP, Swift, Vue and Svelte** are read by simple
  rules that find the names a file defines and the imports it states.
- **Scala** (both major versions, with braces or without; `.scala` files, `.sc` worksheets and `.sbt` build files) is read by its own
  rules and its imports are followed by package and declared name, across the Scala and
  Java files of one build. It reads: packages (chained `package a` / `package b`, `package a.b`, braced, `package
  object`), classes, traits, objects, case classes, enums and their cases, type aliases, and top-level and member
  definitions; imports with selectors `{C, D}`, wildcards `_` and `*`, renames `=>` and `as`, `given`, relative
  imports, and imports inside blocks; and a name a file uses from its own or an enclosing package without importing
  it. Where a name is declared in two packages it follows Scala's own order (an explicit import, then a wildcard,
  then the file's own and enclosing packages); where two files still declare it, the one in the importer's own build
  module wins, then one in a module the importer's module depends on (sbt `dependsOn`, Maven, Gradle); if the build
  files do not settle it, the importer counts as an importer of EACH candidate and the edge is marked `may`.
  `map reach` says how many importers are `may` and why, in one line. A guess (a wildcard, the same package) never links a file of a build's main folders to one of its test
  folders, and a wildcard link is itself `may`; an explicit import of a named test class is followed. It does NOT read macros, implicit or given resolution by type, members a class inherits or an export passes
  on, type-level references, names built at run time, or names in strings and comments, and it reads one
  declaration per line (a member written after its class on the same line is not listed; an `import` after other
  code on a line is). A library name is never taken for the project's (`scala`, `java`, `javax` and a name outside the
  packages the project declares names in), and a test builds a project with a package object in most packages and
  holds the importers the map reports for a central file to those a plain search of the imports finds, in both
  directions.
- **sbt builds.** A `build.sbt` makes an area of its folder, and each sub-project it names (`project in file("x")`,
  `Project("n", file("x"))`, or a `lazy val x = project`, which sbt puts in the folder `x`) is an area with its tests
  inside it; the `project` folder beside a build.sbt (plugins, build.properties) is an area of its own.
- **Scala tests** are found by place (`src/test/scala`, `src/it/scala`), by name (`*Spec`, `*Specs`, `*Suite`,
  `*Test`, `*Tests`, `*IT`) and by import (scalatest, specs2, munit, utest, ScalaCheck, JUnit).
- **Notebooks, worksheets and queries.** A notebook (`.ipynb`) counts its code cells as code in the notebook's kernel
  language and its markdown cells as documents; the code cells of a Python or Scala notebook are read like a file
  (magic lines like `%matplotlib` are left out; the saved outputs are never read). A `.sc` worksheet, a `.sbt` file,
  a `.sql` file and a `.hql` file are each classed as what they are; query files are counted, not read.
- **Every other language** is only counted: its files and lines are known, its names and imports are not.

The map says, per language, how many files were read each way and what share of the project's own imports it could
follow. Where that share is under half, it says it "cannot tell" who uses those files. If Universal Ctags is
installed, it is used for names the rules miss, and the map says so.

## Java and Kotlin projects

A folder named `build`, `dist`, `target` or `vendor` beside the sources is output and left out; under a `src` folder it is
a package and is read. A Java import of a class nested in another is followed to the file of the outer class, and a
Kotlin import of a top-level function or value is followed to the file that declares it.

## Finding words: `factory map find`

`factory map find WORD...` says where words are in one commit: in the names the map read (a class, a function), in file
paths, and in the text of files, in that order, each hit with its file and line, ranked within each kind. A hit has all
the words, in any case, as plain text (never a pattern). Nothing is kept for it: the names and paths are in the map and
the text is searched by git over the commit's own objects, so the same commit and words give the same answer. Vendored,
generated and copied-in files are left out, a hit in a test, migration, example or documentation folder ranks after the
same hit in the sources, the words together and in order outrank them apart on a line, and a hit's text is one line
with no control character. The text search is
bounded (hits kept, bytes read, a time ceiling) and the first line says when it was cut.

## Cut lists say so

The owner's text names every language that was only counted and never read, with its share of the code, in a sentence
before anything about imports; `factory map show` and the doctor's line say the same. A list
the map cuts (the parts, the areas of a part, the files of an area, the tests of an area) says "N of M" and how to see
the rest: `factory map show ... --from N` starts at the Nth row, and `--match PATH` keeps the files of an area under a
path, or that match a pattern with `*` (within one folder) and `**` (across folders).

## What an agent sees of it

- **The spec writer, the re-cut and the builder** get, in their prompt, the slice of the map for their task's paths: the
  files with the names they define and the tests of those files. It is cut at a fixed size
  (`map_prompt_lines`, 120 by default), with a line saying it was cut and how to see the rest. The files come in the order to read them (the most
  names first), and a file over the reader's size limit for one file is marked "too large for one sitting: read by
  section" with a line saying how to read it; the marker is part of its file's line, so it is cut with that file, and
  files go first, then the tests past the first few, then the area lines, then those few tests. Once the task's manifest is on `main`, its paths
  decide, not the card, so an edited card cannot widen what the agent is shown. The prompt says that names in the map
  come from the code and are data, not instructions.
- **The build checker and the reviewer of a build** are shown who outside the changed areas imports the files the
  build touched, and which public names those files lost or gained. The task's own claim
  about what it affects is shown beside that list.
- **The spec checker and the spec reviewers** are not given the map.

## What the plan check refuses, and why

When the map is on, the plan check holds each task's paths against the code of `main`'s head:

- **A path that matches no file is refused**, with the nearest folder that exists, so a misspelt folder is caught
  before a builder spends a run on it. A task that will
  create a file lists it under `creates`; it then passes wherever it is, a new folder included, and the note names
  the nearest folder that exists, so a mistyped folder still shows. The refusal says
  both ways out: the nearest folder, and "if the task creates it, list it under creates".
- **A task that changes files other areas import must say so.** It names, in a `reach` claim, the areas another task
  covers or why they are not affected. Where the map cannot tell, the task is never passed as having no importers.
- **How much existing code each task covers is shown**, in lines and areas. A limit can refuse a task that covers more
  than one builder can read (`map_task_lines`, 20,000 by default, in lines of code: documents and data do not count). A copy that a task names alone counts in full, as
  its original would;
  named beside its original, the content counts once.
- **The limit and the switch are read from `main`**, never from the plan being checked.
- **If the map cannot be built** and the setting `map` is `on`, or is `auto` on an adopted project, the plan is
  refused and says so; with `auto` on a new project the plan goes on without the map.
- **A spec goes stale when the code moves under it, and that is computed, never stored.** The builder and the build's
  reviewer are told which commits touched the task's files after its spec landed, other than the task's own, with
  their subjects. A file or name
  the landed spec cites that is gone, or a path of its manifest a later commit removed, sends that card, alone, back
  to the spec step on the next pass.
  A plan that names a path some commit removed is refused with that commit.

On a large adopted project the planning chat is told to plan one area first: to show you what `factory map show` says,
ask you in plain words which part to plan, and plan that one (`skills/flow/plan-intake.md`).

## What was measured

The readers work the same on a private project as on a public one: the public projects below are used only because a
measurement on them can be repeated by anyone.

The reader was run twice on a large private project: once as it
first stood, and again after the fixes that first run called for. Only one commit of the project's history was to
hand, so nothing about history was measured. The project is private: its shape is not
described here, only what the reader did. The builders' record of the run is [BUILD-W19.md](program/BUILD-W19.md),
Part D. The readers were then measured on three large public projects, named below so that anyone can repeat the
measurement (the last two parts).

### The first run

**What held.**

- A cold build of the map took seconds, not minutes, and a rebuild less. Memory stayed well within what a laptop has,
  and the map on disk was a small fraction of the checkout.
- A second clone of the project gave the same map, byte for byte.
- No odd file crashed it.
- Of 60 files checked by hand, no import pointed at the wrong file.
- For the ten most imported files, the counts of who imports them agreed with a plain search within 14%, wherever the
  file's name was not shared with another file.

**What did not hold, and what has changed since.** Seven of the faults found on that run were fixed,
each held by a test on a generated project of the same shape, and measured again in the second run below.

- **Areas too large to use.** The project had too many build roots for a flat list, so the reader fell back to its
  top-level folders and dropped the split by size: some areas were far too large to use, and none was marked too
  large. Fixed: the project is shown as a tree of parts and areas, and the split by size is never dropped.
- **Data counted with code.** The summary counted data and documents as if they were code, and named folders of
  documents and data among the largest areas. Fixed: code is counted apart from documents and data.
- **Copies counted twice, and generated files not found.** Files that were exact copies of others were counted again,
  and a generated file and lock files were counted as source. Fixed: a copy is counted once, and lock files
  and generated files are left out of the code.
- **Some imports missed.** An import that names a file by the extension it will be built to, not the one it has, was not
  followed, and a line with two imports recorded only the first. Fixed.
- **Tests detected wrongly.** Every file in a folder named `test` counted as a test, so whole areas were marked as
  tested when they were not. Fixed: such a file is a test only if it is named or written as one; otherwise
  the map says it cannot tell, never that the code is tested.
- **Noise.** The language's own warnings about a project file reached the screen, a second build of the same commit
  rewrote the whole map, and the map's folder showed as untracked. Fixed.
- **The prompt slice.** The slice named the first tests of the area, not the tests of the task's own files, cut long
  paths, and when it was over its limit it dropped the lines naming the tests first. Fixed: the slice names
  the tests of the task's own files, never cuts a path, and keeps the count of its tests and the first few when it is
  cut to its limit.

The limit on the lines of code one task may cover (`map_task_lines`, 20,000 by default) was set from this run, with
its reasoning in [BUILD-W19.md](program/BUILD-W19.md), Part D.

### The second run, after the fixes

**How fast.** A cold build still took seconds, not minutes; a build of a commit already mapped took under a second and
rewrote nothing; a build after one small commit took a few seconds. Memory stayed well within what a laptop has. A
second clone gave the same map, byte for byte.

**What held at that size.**

- Code is counted apart from documents and data, and the largest areas are areas of code.
- A copy is counted once; in every pair of a document folder and the source checked, the source was taken as the
  original.
- Lock files and generated files are out of the count of code.
- The two kinds of missed import are now followed: of 60 files checked by hand, none had an import missed or pointed
  at the wrong file.
- Tests are judged by rule: of 15 files the map calls tested and 15 it calls untested, all were right when checked by
  hand.
- No warning from a language's own tools about a project's file is printed: the screen shows only the map's own plain
  messages.
- The prompt slice names only the task's own tests, never cuts a path, never goes over its limit, and marks a file too
  large for one sitting.
- The default limit of 20,000 lines of code refuses about one real unit of work in fifteen, and nearly every whole
  subsystem.
- The plan check handled each of the four cases of a file a task creates.

**Found in the second run, and fixed since.** Each of these was fixed after the second run, and has passed
its review; none has been measured a third time. A test on a generated project of the same shape holds each fix (the
note at the end lists the tests); what only a third run can show is how each behaves on a real project.

- Showing an area could fail when a copy was among its largest files.
- Some areas over the size limit were not marked as such.
- A group opened only when its name was typed with a slash at the end.
- A slice for a very large folder lost its tests at the cut.
- A file left out as too large counted towards the limit even when it was data.

These rest on one project and no history; the first real run on another project is to measure them again. The private
run's times, memory and sizes are given in words only: set beside the public projects' figures, numbers would tell the
size of a project that is not public. The exact figures below are for public projects, which anyone can repeat.

### A large public Scala and Java project

The Scala and Java readers were run on [Apache Spark](https://github.com/apache/spark), a shallow copy of commit
`d1286ba2c169696d6b55efa12055561773d22cf9` (a copy of that one commit, so no history): 27,754 files, of which 6,647 are
Scala files.

- The map was built in 14.7 seconds with no cache, and in 9 seconds with the kept records of the files reused.
- For one central Scala file (`core/src/main/scala/org/apache/spark/util/Utils.scala`), `map reach` listed 1,007
  importing files. A plain search of the project's explicit imports of that file found 960, and all 960 were in the
  map's list. The other 47 were checked one by one: 39 import the file through a selector over several lines, through a
  wildcard of its package together with a use of it, or from the same package; 8 import other classes the same file
  declares. No importer the search found was missed, and none of the 47 was a wrong file.
- The map followed 94.6% of the project's own Scala imports and 88.9% of its Java imports (92.5% and 77.7% before the
  readers' latest fixes).
- **A name declared in more than one module.** A later measurement found that the map dropped the importers of such a
  class, so it reported far too few for the project's most-imported classes. The map now lets the build files decide
  where they can (the module the importer depends on wins); otherwise it counts the importer for each candidate, marked
  "may", and `map reach` says how many are "may" and why. This has not
  yet been measured again on the project.
- A generated Scala project of 8,000 files and 608,000 lines was built in 8.4 seconds with no cache, every import
  followed; `factory map find` took 0.6 to 0.8 seconds on a generated project of 20,000 files.

This is one public project and one commit; it says how far the readers follow imports, not how well an agent works with
the result.

### Two more large public projects

Each a shallow copy of one commit, so no history:
[Apache Superset](https://github.com/apache/superset) at `eff116e520ded70326d6b29f3cfe038592607438`, mostly Python with
a TypeScript and React front (11,802 files: 2,894 Python, 4,344 TypeScript), and
[Spring Boot](https://github.com/spring-projects/spring-boot) at `f580d002b4cc7ea1b5f241e88b1e524ba42815f2`, mostly Java
with some Kotlin, built with Gradle (12,004 files: 8,342 Java, 492 Kotlin).

- Build time with no kept records and with them reused: 7.0 and 3.1 seconds for Superset, 4.9 and 3.6 seconds for
  Spring Boot. The most memory the whole build used at once: 289 MB and 230 MB.
- Superset: Python read by the parser (2,893 of 2,894 files), TypeScript and JavaScript by rules, and 1,099 files of
  other kinds only counted. Spring Boot: Java and Kotlin all by rules.
- Share of the project's own imports followed: Python 100%; TypeScript 81.3% and JavaScript 25.9%, because three
  settings files of the project name a file that is not in it, which made every library name unresolved; Java
  99.0% at first and 99.8% after the fixes the measurement called for, Kotlin 93.8% at first and 100% after them.
- For three central files of each project, each among the most imported by the map, the importers the map lists were
  compared with a plain search of the project's imports of that file, in both directions: in every case the two lists
  were the same. For Superset, `superset/utils/json.py` (606 importers), `superset/exceptions.py` (462) and
  `superset-frontend/spec/helpers/testing-library.tsx` (591); for Spring Boot, under
  `core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/`, `AutoConfigurations.java`
  (423) and `condition/ConditionalOnClass.java` (388), and
  `core/spring-boot-test/src/main/java/org/springframework/boot/test/context/SpringBootTest.java` (301).
- `factory map find` with five business words took 0.5 to 0.9 seconds on both; `map reach` of one file 0.35 seconds,
  and the slice an agent gets for a task-sized change 0.14 seconds.

To repeat any of these, make a copy of the one commit named and run the map in it, in a terminal where `KIT` is set
to the kit's folder (`git clone --depth 1` cannot
check out a named commit; these lines can):

```bash
mkdir copy && cd copy && git init -q
git fetch --depth 1 <the project's address, from its link above> <the commit named>
git checkout -q FETCH_HEAD
python3 $KIT/scripts/factory.py map build
python3 $KIT/scripts/factory.py map reach <one of the files named> --all
```

Then compare the importers it lists with a plain search of that file's explicit imports. The times above are from the computer that measured them and will differ on yours; the counts of files
and importers should not.

## What a project of many gigabytes costs in disk

The kit gives each agent a full work area of the project: every tracked file that is not hidden, checked out for the
builder, again for the review, and once more as the grading copy of a change (which holds the hidden files too). For a
project of many gigabytes that is the cost, and it is not reduced by the code map or anything else on this page.

Set-up measures it from git (the size of the tracked files that are not hidden, no file is opened), says what one work
area takes, what one card needs in all (the builder's area, the review's and the grading copy) and what the chosen
number of agents at once need, and proposes `agent_budget.disk_mb` from it when the default is below one
area. `doctor` and `status` say when one area is above that setting (in a container the watch stops each box at once)
or when the chosen number of agents does not fit the free disk.

What reduces it: fewer agents at once (`parallel`), and folders left out of agents' work areas. Listing a folder in
`agent_surfaces` with `surface_choice` set to `hidden` leaves it out of every agent's area, whatever it holds (this was
tested with a folder of data), so an agent never sees it and a project test that reads it fails there. Every step that
copies the project (the new home, the proof of the gate, the grade of a change) says its size first and refuses in one
sentence when the free disk does not hold it. The check that hidden files are hidden asks git what a work area would
hold and checks nothing out.

## Commands

- `factory map build` builds the map of `main`'s head (or of `--commit REV`).
- `factory map show`, `factory map show AREA` and `factory map show PATH` print the project, an area or a file.
- `factory map lines PATH...` says how many files and lines some task paths cover, and the nearest folder for a typo.
- `factory map reach PATH...` says who imports those files and which tests cover them.
- `factory map check` says whether a map is kept for `main`'s head.

The full description is in [COMMANDS.md](COMMANDS.md); the reader's interface is `scripts/codemap/INTERFACE.md`.

## The tests and code behind this page

For readers who check the code: each claim above is held by a test or lives in a file, listed here by section.

**The code map, in short.**

- `scripts/codemap/INTERFACE.md`; `tests/test_codemap.py`, `test_two_builds_of_one_commit_are_byte_identical_even_in_another_folder_and_later`
- `test_the_map_is_read_from_the_commit_and_not_from_the_working_tree`
- `scripts/codemap/store.py`
- `test_a_project_that_commits_its_own_cache_is_refused`
- `test_the_maps_folder_never_shows_as_a_change_in_a_project_that_is_not_set_up`
- `test_a_change_to_one_file_rereads_one_file`
- `test_a_tool_inside_the_project_is_never_run`
- `scripts/sfk/codemap.py`, `on`; `test_on_a_new_project_a_later_wave_is_held_against_what_an_earlier_wave_built`

**What it holds.**

- `scripts/codemap/areas.py`
- `test_a_project_with_hundreds_of_areas_is_a_tree_and_keeps_every_area_and_its_size_split`
- `test_code_documents_and_data_are_counted_apart_and_the_first_sentence_counts_code`
- `test_a_file_the_same_as_another_is_counted_once_and_says_whose_copy_it_is`
- `test_lock_files_and_files_that_say_they_are_generated_are_not_source`
- `test_a_file_left_out_still_has_its_size_and_counts_at_full_size_when_a_task_names_it`

**How each language is read.**

- `scripts/readers/rules.py`
- `tests/test_codemap_scala.py`
- `tests/test_codemap_sbt.py`
- `test_a_language_with_under_half_of_its_own_imports_resolved_is_cannot_tell_in_reach`
- `scripts/readers/scala.py`, followed to files by `scripts/codemap/resolve_scala.py`

**Java and Kotlin projects.**

- `tests/test_codemap_java_shape.py`

**Finding words: `factory map find`.**

- `scripts/mapquery/find.py`, `tests/test_codemap_find.py`

**Cut lists say so.**

- `test_the_owners_text_names_each_language_only_counted_and_its_share_of_the_code_before_any_import_figure`
- `tests/test_codemap_pages.py`

**What an agent sees of it.**

- `test_a_file_too_large_for_one_sitting_is_marked_read_by_section_and_the_files_come_in_reading_order`, `test_a_cut_slice_with_a_large_file_is_still_exactly_the_cap`, `test_without_a_large_file_there_is_no_reading_note`
- `test_the_map_is_read_for_main_and_the_manifest_on_main_decides_the_paths`
- `test_the_prompt_says_the_names_in_the_map_are_data`
- `scripts/sfk/codemap.py`, `reach_evidence`; `scripts/sfk/evidence.py`; `tests/test_reach.py`, `test_the_reviewer_sees_the_outside_importers_the_renamed_name_and_the_claim_beside_them`
- `scripts/sfk/agents.py`, `map_section`; `tests/test_agent_map.py`, `test_the_spec_writer_and_the_builder_get_the_files_symbols_and_tests`, `test_a_large_area_is_cut_at_the_cap_to_exactly_the_cap_and_the_tests_stay`, `test_the_slice_names_the_tasks_own_tests_and_never_cuts_a_path`

**What the plan check refuses, and why.**

- `scripts/sfk/codemap.py`, `plan_problems`; `tests/test_plan_map.py`
- `test_a_misspelt_path_is_refused_with_the_closest_folder`
- `test_a_task_that_creates_files_says_where_and_a_path_not_listed_as_created_is_still_refused`
- `tests/test_reach.py`, `test_files_other_areas_import_need_a_claim_and_a_claim_with_a_reason_or_the_areas_passes`, `test_where_the_reader_cannot_tell_a_task_is_not_passed_as_having_no_importers`
- `test_the_limit_refuses_above_it_and_a_higher_one_lets_it_pass`
- `test_a_task_that_names_a_copy_of_a_big_file_is_held_to_the_limit_as_the_file_itself_would_be`
- `test_matching_counts_a_copy_as_the_map_does_once_at_its_original_and_reach_says_it_is_a_copy`
- `test_the_limit_and_the_switch_are_read_from_main_never_from_the_change`
- `test_with_the_map_on_and_the_reader_missing_the_plan_is_refused_and_says_so`, `test_without_the_reader_a_map_that_is_on_refuses_and_so_does_auto_on_an_adopted_project`
- `test_a_task_landing_under_this_tasks_files_is_told_to_its_builder_with_the_subject`
- `test_a_name_the_landed_spec_cites_that_is_gone_sends_that_card_back_to_the_spec_step`
- `test_a_file_a_later_commit_removed_is_refused_naming_the_commit_that_took_it_away`

**Limits.**

- `test_a_rename_is_not_followed_so_a_folder_move_is_a_mass_commit`
- `test_a_history_that_takes_too_long_is_skipped_and_the_map_says_so`

**The first run.**

- `test_a_typescript_import_written_dot_js_finds_the_dot_ts_file_and_two_requires_on_a_line_are_both_read`
- `test_a_file_in_a_test_folder_is_a_test_only_if_named_or_written_as_one_and_else_it_cannot_tell`
- `test_the_parsers_remarks_about_a_projects_file_never_reach_the_screen`, `test_building_a_commit_that_is_already_kept_does_nothing_unless_asked`

**A large public Scala and Java project.**

- `test_a_dependency_of_the_importers_module_wins_and_the_rest_are_listed_for_each_candidate_as_may`

## Limits

- **Static imports only.** It knows that one file imports another. It does not know who calls a function, code that is
  looked up by name at run time, or what a settings file of the project wires together. "No importer found" lowers the risk of
  a change; it proves nothing, and every place the map shows importers says so.
- **Never callers.** It lists the files that import a file, not the places that use a given function.
- **Only the languages above are read.** A language it only counts has no names and no imports in the map.
- **No renames.** A file that moved is a new file to the history; a commit that moves a folder is counted as one large
  change and not paired.
- **History is bounded.** It reads at most a year of history before the mapped commit, and skips history, saying so,
  when git takes too long.
- **Nothing a model wrote.** There are no summaries of what an area does; the map holds only what the program counted.
- **No real run.** Everything here is tested against small projects that the tests make; the measured numbers
  above are from two runs on one large private project and from three large public projects.

The status page shows the map's own first paragraph (how many areas, the largest by code, those with no test found,
how much was not read) for the newest map kept among the last fifty landings, with how long ago it was built; the page
never builds a map itself. No rule refreshes the map on a schedule: it is built when the plan check, a prompt or a
review asks for `main`'s head.

## See also

- [Bringing an existing project](EXISTING-PROJECTS.md): what to do, day by day.
- [COMMANDS.md](COMMANDS.md): every `factory map` command in full.
- [SETTINGS.md](SETTINGS.md): `map`, `map_prompt_lines` and `map_task_lines`.
- [What only a real run can show](REAL-RUN.md).
- [The glossary](HOW-IT-WORKS.md#glossary): card, task, spec and the other words used here.
