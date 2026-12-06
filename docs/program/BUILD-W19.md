# Wave 19: a map of the code, and three habits of teams that finish in days

This is a plan, as of 26 November 2026, for wave 19 of Kilburn's own build; status: built in the third landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

## Why

The owner asked a plain question: when the factory adopts a very large half-built project, does it read the code to
understand it, and how does it keep what it learned? A study answered: it does not. The kit never opens a source
file to look inside it. Adoption records a project's process, checks, history and documents, and nothing about the
structure of its code. A task's paths are checked for their shape only, so a task called small can cover sixty
thousand lines. Nothing is remembered about one area of the code from one session to the next.

A second study read what is published about long, parallel agent work that finished in days. The kit already has
the two things those accounts credit most: a test that judges the work exists before the work, and builders that
never write the same file. It lacks three smaller ones, which are the second part of this wave.

The full design is [DESIGN-code-map.md](DESIGN-code-map.md); the research with its sources is
[RESEARCH-long-running-agents.md](RESEARCH-long-running-agents.md). Where this file and the design disagree, this
file rules.

## Rulings

- **The map is computed, never landed.** The design lands the map on main through a new kind of change. That would
  move main after every landing and make every open change catch up. The map is a pure function of one commit, like
  the page: whoever needs it builds it for the commit in front of them and keeps it, keyed by that commit, in the
  factory's own ignored folder. Two builds of one commit are the same byte for byte, and a test holds that. So there
  is no stale map, no map change kind, and nothing of the map to approve. The design's "staleness rule" and its
  landing task fall away; the plan check and the runner build or reuse the map for main's head themselves.
- **What agents write is state, and lands.** Notes about an area ("what we learned here") are written by agents, are
  checked by the reviewer, name the commit they describe, and land like lessons, with the owner's approval in a
  batch. They enter an agent's prompt inside the fence for text that is not trusted.
- **The reader lives beside the core, not in it.** The code that reads a project is a package of its own,
  `scripts/codemap/`, standard library only, with its own tests and its own ceiling of 2,700 lines (2,500 until the study of a large project; decided in wave 19) held by a test
  like the core's. The core calls it through one small module. The core's ceiling does not move.
- **It says how it read each file** (by the language's own parser, by rules, or by size only) and what share of the
  imports it could resolve, on the map and to the owner. It never claims to understand what it only counted.
- **No model builds the map.** A model may add one short summary to an area, marked as a model's words and dated by
  the commit it describes. Nothing decides on a summary.
- **The limit of lines one task may cover is a setting with a default that is measured**, on the large project of
  the scale study, not guessed. Until it is measured the plan check reports the number and refuses nothing on it.
- **On by itself for an adopted project**, where it matters; a new project may have it too. The owner is asked
  nothing: the page tells them, in three plain sentences with numbers, what the factory found.

## Part A: the code map

Each task is the design's task of the same number unless said otherwise, with its "done when" and removal proofs.

### For builder 11 (the reader: `scripts/codemap/`)

- **M1.** Inventory, areas and sizes; `factory map build` and `factory map show`; the cache keyed by commit and by
  file content; the skip rules for generated, vendored and oversize files. Design task T1, without landing the map.
  **Done when** also: two builds of one commit are byte-identical; a one-file change re-reads one file; the package's
  own ceiling test fails above its ceiling (2,700 lines: "Ceiling decided: 2,700 lines, by the coordinator, in wave 19, because the reader measured on a large project needed 2,584 for D1 to D6 and the review fixes.").
- **M3.** Python by its own parser: public symbols, imports, which area imports which, the tests of an area (by
  import and by name), `factory map reach <file>`. Design task T3.
- **M5.** Other languages by a small table of rules; a tool the project already has (ctags, the language's own
  lister) is used only when present and its use is named. The share of imports resolved is shown per language.
  Design task T5.
- **M6a.** History: files that change together, hot spots, files too large for one context. Design task T6, the
  reader's half.

### For builder 12 (the kit's use of it)

- **M2.** The plan check holds each task against the map: its paths match real files; the lines they cover are
  counted and shown, and refused above the limit once the limit is measured; the number of areas one task touches.
  Design task T2, without the stale-map rule.
- **M4.** What an agent is given: the spec writer, the re-cut and the builder get the slice of the map for their
  task, bounded, built for main's head; the planning skills read `map show` before choosing files. Design task T4.
- **M6b.** The reach rule: a task that changes a file other areas import lists those places or says why not, and
  the reviewer is given the computed list of outside importers and changed public names to check that claim against
  the real change. Design task T6, the kit's half.
- **M7.** The owner's view and adoption: adoption builds the map and prints its summary (nothing of the map is
  recorded: it is computed, and a recorded number would go stale); the page never builds the map and shows it only
  when one is kept for main's head; it says, in three plain sentences with numbers, how many areas, which are largest, which have no tests the factory can find and how
  much it could not read; doctor says the same in one line. Design task T7, without the landing kind.
- **M8.** Notes about an area, landed like lessons. Design task T8.

## Part B: three habits from the research (assigned when wave 18 is closed)

- **N1. What was tried, and why it failed.** Each attempt on a card leaves one short line on the card, written by
  the runner from the attempt's own result, that the next attempt must be given and may not repeat. **Done when:**
  a second attempt's prompt holds the first's line; removing it fails a test through the runner's tick.
- **N2. A fast check a builder runs itself.** Set-up finds or is given one command that starts the project and runs
  a small, quick part of its tests; every build session runs it first and before it pushes; the gate still runs
  everything. **Done when:** a build that breaks the fast check is told before the gate runs; a project with no
  such command loses nothing.
- **N3. What a card cost.** The wave report shows, per card, the time, the attempts, the review rounds and the
  tokens where the tools report them, so the number of cards built at once is set from evidence. **Done when:** the
  report shows them, computed, for a walk of two cards.

## Rulings added after the design was reviewed

The reviewer of this wave read the design before any code was written and found five weak points. All five are
accepted and amend the design.

- **"A pure function of one commit" must be true.** No window is measured from the clock: history windows are
  anchored to the commit's own date and a count of commits. A shallow clone is detected and said. The map names the
  reader's version and the Python version that read it; the promise is: same commit, same reader, same Python
  version, same bytes.
- **Cost has a ceiling.** History is cached and extended, never recomputed whole; no rename detection by default;
  every stage has a limit on time and memory and says "skipped: took too long" rather than hang. A timing test on a
  generated repository of twenty thousand files is part of "done".
- **Areas are stable, and notes do not hang on them.** Notes are keyed to file paths and commits. Build files under
  test, fixture, example and vendored folders make no areas. The number of areas has a cap with a stated fallback.
- **Nothing skipped is invisible.** A skipped file keeps its size and counts in full when a task names it. The share
  of imports resolved is counted against the project's own imports; below a threshold, "no importers found" is told
  as "cannot tell".
- **Reach is evidence, not proof**, and says so. One hop through a file that only passes names on is followed;
  the list is cut at a stated length and says it was cut.

## Part C: what the scale study found

A study ran the kit, with the network off, on a large private project. The basic
commands answered at once and adoption finished in reasonable time. What failed is below. None of it showed in the
go-ahead rounds, whose half-built project had a few dozen commits: a round on a small project proves nothing about a
large one, and the next rounds include one at this size. The project is private: this file says what the kit did,
not what the project holds.

### For builder 6 (the adoption record)

- **C1. The record is bounded, ranked and readable.** Adoption wrote a record far over the limit and put it
  in one change, against the kit's own limit of four hundred lines a change; nearly all of it described generated
  copies. The record that lands is a few hundred lines at most: findings grouped by area and by kind, counted, with
  the ten that matter chosen by a stated rule that is not file order. Generated and duplicate content (files that
  are byte-for-byte copies, folders of snapshots) is detected and reported as one line with a count, not as
  thousands of findings. The full detail is computed on demand and never lands. **Done when:** on a generated
  project with five thousand documents of which most are copies, the landed record is under four hundred lines and
  the page's ten are not the first ten by name; removing the grouping or the copy detection fails a test.
- **C4. Nothing in adoption grows with the square of the project.** Documents were compared pair by pair (far more
  pairs than documents) and git was started three times per document. One pass, batched reads. **Done when:** a timing
  test with ten times the documents takes about ten times as long, not a hundred.
- **C7. An adopted project's own oddities are told, not treated as the factory's faults.** Two files whose names
  differ only by case, outside the plan's own files, made the plan check fail; the project's own scheduled jobs were
  doctor "problems". Both become information with a count, in the owner's words, and stop nothing of the factory's.

### For builder 3 (set-up and the gate at size)

- **C2. The gate is judged in a project that can run.** Adoption and the proof that tests catch a planted fault ran
  the tests in a clean checkout with none of the project's packages installed, and dropped the packages of inner
  folders: a healthy project would have been called failing. The set-up command the merge job already honours is
  honoured there too; set-up recognises a workspace of many packages and its own runner, not only the top folder's
  file. The proof plants its fault in ONE area and runs that area's tests, with a time limit and a way to go on
  after one, never every file at once on two full copies of a large project. **Done when:** on a generated
  workspace of several packages with inner dependencies, adoption reports the gate green; the proof for one area
  finishes within its limit; with the set-up command not run, a test fails.
- **C6. The planning skills work by area.** "Repair every document in one change" and "stop only when every area is
  answered" cannot be done on a project with very many documents and areas. For an adopted project the first plan
  is for ONE area, chosen with the owner in plain words from the map's top page; documents are left as they are
  unless a task needs one. **Done when:** the skills say so, in at most sixty lines each, and the plan check
  accepts a plan that names its area.

### For builder 5 (the scan and reading GitHub at size)

- **C3. The secret scan finishes, shows progress and keeps what it found.** On the whole tree it was projected at
  a very long time, printed nothing until the end and lost everything when stopped; it never looks at history. It skips
  what is generated or copied (the same detection as C1), works file by file with a progress line, keeps partial
  results, can be run again from where it stopped, and has a separate bounded pass over history. **Done when:** on
  a generated project of that shape it finishes within a stated time; stopped half way it reports what it had;
  a secret in an old commit is found by the history pass.
- **C5. Reading GitHub does not time out on a large project.** Every list was read to its end inside one call with
  one time limit, and open pull requests were read one by one. Lists are read a page at a time, each with its own
  limit, with a plain "still reading" line; per-request reads are batched; when GitHub says to slow down the kit
  waits and says so. **Done when:** against the in-memory GitHub with five thousand closed and five hundred open
  pull requests, adoption, health and the lessons step finish; a slow page fails only itself and is tried again.

### For builder 11 (after M1)

- **C8. What to read first.** Given a task's paths, the map names the files to read first with their sizes and
  marks any file too large for one sitting as "read by section". This is part of the slice an agent is given (M4).
- **C9. The limit is measured.** The default for the lines one task may cover is set from the large project: the
  coordinator runs the reader on it and gives the numbers.

## Part D: what the reader did on a large project (C9, measured)

The reader was run once on a large private project. Only one commit of its history was to hand, so nothing here measures history. The project is
private: its shape is not described here, only what the reader did.

What held: a cold build took seconds and a rebuild less; the largest process used a small part of a laptop's memory; a second clone gave
the same bytes; no odd file crashed it; of the files checked by hand no import pointed at the wrong file; the counts
of who imports the ten most imported files agreed with a plain search wherever the file's name was not shared.

What did not hold. Each is a task, with a test through `factory map` on a generated repository of the same shape,
and a removal proof.

### For builder 11 (the reader)

- **D1. Areas a person can use, at any size.** The project split into more areas than the cap allowed, so the
  reader fell back to top-level folders and dropped the split by size: some areas were far over the size limit, and
  none was marked too large. Rule: no area is ever over the size limit without saying so; a project too large for a
  flat list is a tree (a top level of a few dozen groups, each opening into areas); the fallback never drops the
  split. The owner's text names the top level only.
- **D2. Code, documents and data are counted apart.** The owner's text gave one total that was mostly data and
  named code languages as what it was "mostly" made of; the largest areas it named were documents and data. The
  first sentence counts code; documents and data are a second number; the largest areas are the largest by code.
- **D3. A copy is counted once, and generated files are found.** A large share of the code lines were byte for byte
  the same as files elsewhere; generated detection found nothing, while a large generated file and the package
  managers' lock files were counted as source. A file whose contents are the same as another's is recorded as a
  copy of it (git already knows: the same blob) and counted once; lock files and files that say they are generated
  are data.
- **D4. Imports missed.** An import written `./x.js` whose file is `x.ts` is not resolved; a line holding two
  `require()` calls records the first only.
- **D5. What counts as a test.** Any folder named `test` made every file in it a test, so one file in such a folder
  marked every file of that name "tested", and "has tests" was wrong for whole areas. A test is a file the
  project's own test rules would run, or one named as a test of the file beside it; where the reader cannot tell,
  it says "cannot tell" and never "tested".
- **D6. Quiet and tidy.** Python's own warnings about a project's file reach the screen as raw text; a second build
  of the same commit repeats work that is already done; the map's folder shows as untracked in a project that has
  not been set up (it must be ignored by a file of its own inside the folder, or refuse with the reason).
- The package's ceiling of 2,500 was set before the reader had met a large project. Ceiling decided: 2,700 lines,
  by the coordinator, in wave 19, because the reader measured on a large project needed 2,584 for D1 to D6 and the
  review fixes.

### For builder 12 (the kit's use)

- **D7. The slice names the task's own tests.** The prompt slice listed the first six tests of the area, not the
  tests of the files the task names; paths were cut at 100 characters. A cut path is useless to an agent: a path is
  never cut; if the slice is over its limit, whole lines go, least useful first.
- **D8. The cut keeps what matters.** The limit of 120 lines gave 121, and the cut dropped the lines naming the
  tests and the commands. The tests and the commands are the last to go; a test holds the count exactly.
- **D9. The default limit, measured.** `map_task_lines` defaults to 20,000 lines of code (documents and data are
  not counted towards it). Measured on the one large project, over its real units of work (a code file with
  the files that import it, or a folder three levels down), 20,000 lets nearly all of them through and stops
  a task that names a whole subsystem. It is one project and no history: the setting's row says so, and the first
  real run on a second project measures it again. `map_prompt_lines` stays 120: a slice for one file is under ten
  lines; most folder slices are cut at it.
- **D10. A plan that names a file the task will create.** With the reader present, a path that matches no file is
  a problem unless the task lists it under `creates`. A listed path passes wherever it is: a task may make a
  folder. The first fix named "the nearest folder" by likeness, which told the plan's reviewer the folder the
  writer meant and hid a mistyped one. Rule: the note names the deepest folder that really exists and each new
  folder the path makes; a new folder whose name is close to one beside it is refused with both names, unless the
  task lists that folder itself under `creates`. A path not listed says how to list it. The planning skills and
  docs/FORMATS.md say it; the walks' plans are right; the demo is green.

## Part E: the reader measured again after the fixes

The same private project, the same method, after D1 to D10 had passed review. The project is private: this says
what the kit did.

Held at that size: a cold build in seconds, a commit already mapped in a moment with nothing
rewritten, the same bytes in a second clone; code counted apart from documents and data; copies counted once, with
the source side kept as the original in every pair checked; lock files and generated files out of the code count;
the two kinds of missed import followed, with none missed and none wrong in the files read by hand; the files the map
calls tested and those it calls untested all right by hand; nothing but plain words on the screen; a prompt slice that
names only the task's own tests, cuts no path and never passes its limit; the default limit of 20,000 lines of code
refusing a small share of real units of work and nearly every whole subsystem; the four cases of a file a task
creates.

Not held, each a task with a test on a generated repository of the same shape and a removal proof.

For builder 11: showing an area fails when a copy is among its largest files (E1); files sitting directly in a
folder that also has folders become an area with no size check, so some areas are over the limit and not marked,
and the owner's text undercounts them (E2); a group opens only when its name is typed with a trailing slash (E3);
the interface says a copy is recorded whole and the code records a stub, and the lines a task covers count a copy
at full size where the map counts it once (E4); the owner's text names a file path and counts data as "too large
to read" (E5); a build that does nothing because the checked-out commit is not main's says so (E6); a very large
file that is plainly generated but says nothing of it is marked too large and named as such (E7); the command line
maps the configured main branch, whatever it is called (E8).

For builder 12: a slice for a very large folder loses all its tests at the cut, where the ruling was that tests go
last: it keeps their count and the first few (F1); the slice for such a folder takes ten seconds, so its work is
bounded by what the limit can show (F2); a file left out as too large counts towards the limit only when it is
code (F3); a test where an area's commands exist and survive the cut, since the measured project had none (F4).

## Not building

A search index of meanings, a model-written description of the code as a source of truth, a language server, a call
graph through dynamic dispatch. The design says why for each.

## After the go-ahead

- An area's own test and run commands in the slice: not built (a command read from a project's files is the most dangerous text a
  prompt can carry; it needs a design of its own).
- **The must-keep set stays a record (builder 5, W18-59d).** If it is ever made a gate, three questions come first: who runs
  `must_keep_cmd` later (the merge job on each change, or the machine nightly on main), what a failure does (refuses the
  change, or a page item), and where the recorded set lives (the as-is record on main).
- **An area's own commands in the slice.** The design gave each area its test and run commands, read from the
  project's files. The reader never computed them, and the slice promised a line no project could get; both are
  taken out. A command read from a project's files is the most dangerous text a prompt can carry, so it needs a
  design of its own: where it is read from, who approves it, how it is fenced.
- **More model tools than two.** The kit drives two model tools, each on its own subscription. Other tools and
  models that run on the owner's own computer are not supported; the adapters are the place they would go.
- **History at size.** What changes together and where the hot spots are is tested on generated history only: the
  large project that was measured had one commit to hand.
