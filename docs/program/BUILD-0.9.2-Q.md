# 0.9.3, track Q: three quality limits the owner chose (design only)

This is a plan, as of 2 December 2026, for track Q of release 0.9.3 (a design): three limits in the known-issues list
that the owner chose to lift, KI-12, KI-41 and KI-30, each reproduced against the real code. Status: designed, nothing
built. No product code goes in with this page; the tests are in `tests/test_q092_limits.py`, each fault marked
`expectedFailure` with its id (a test turns into an "unexpected success" the day its fault is fixed: whoever fixes it
removes the mark), and each control passes today and must keep passing. It is kept as written; what is true now is in
the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md). The other model family reviews this design before anyone
builds. Base: the integration branch with 0.9.1 released and main merged. Revised after the other-family review
(two critical points, both in the migration, applied below: where the first design is changed, the part says so).

Each issue has the same parts: what is wrong today (with the line), the design (functions, files, data, migration), the
sibling search (the query and every hit judged), the acceptance tests, what stays not covered (for the known-issues
list), and the line estimate (core is `scripts/sfk/*` and `scripts/factory.py`; whatever can move is in a package).

## KI-12: every acceptance line names what decides it

### What is wrong today
`plan.unseen` (`scripts/sfk/plan.py`) reads an acceptance line for a number or a verb from a list (`planmeaning.WORDS`,
`STEMS`, `SEEABLE`). It reads a verb, not a decider: "shows the total" passes and names no test, command or check;
"the page looks fine" is refused only because "look" is not in the list. On the spec side nothing reads an acceptance
line: `tasks.lint_dir` checks the manifest and that `contract.md` is not empty (and the sections of a risky task), and
`spec-check` is told in prose to look for "a proving command a machine cannot decide". A spec weak from the start is
accepted by the checking side and the approving side, and a weak test that both accept lands.
Reproduced: `plan.unseen('shows the total')` is `''`; `tasks.lint_dir` of a contract whose acceptance is "the page looks
fine" is `[]`.

### Design
Revised: the rule is enforced on the spec side, where the tests exist; on the plan side it is a note on the page.
Running the first design against the kit's own first-day plan and fixtures gave 31 refusals, and at plan time the
named test does not exist yet, so a plan line cannot be held to a test.
1. One rule, one sentence, for both sides: a line names what decides it when it holds one of three things: a test (a
   path under `tests/` or a name `test_<word>`, `file::name`), a command (text in backticks that starts with a word
   the kit's `command_words` can read), or a check (`check: <name>` where the name is a check the task's manifest
   lists in `accept` or the settings name). A line that names none is read as: `acceptance line 2 names nothing that
   decides it (a test, a command or a check): '<first 60 characters>'`, with the file and line, so the owner is told
   which line. The number-or-verb rule stays as it is and is read first: a line the readable rule refuses says that.
2. New package module `scripts/plandecide/decider.py`: `names_decider(line)` returns the kind (`test`, `command`,
   `check`) or `''`, and `problem(line, i)` returns the sentence. Pure functions. The placeholder test (`TBD`,
   `none`, `n/a`, `-`) is ONE function, `plandecide/placeholder.py::is_placeholder(text)`, shared with track C's goal
   contract (its "Deciding observation"); whichever lands first writes it, the other imports it (order below). Both
   rules name a plain sentence and neither has a vocabulary of units.
3. Spec side (refusal): `tasks.lint_dir` reads the contract's `## Acceptance` section (one `- <line>` each; a task
   with no such section is not refused: nothing is invented), calls `decider.problem` for each line, and for a line
   that names a test path checks that the file is one the spec holds (under `tests/acceptance/<id>/` or listed under
   `Tests` in the design part): `the test "<path>" is not in the spec`. The merge job's spec gate already runs
   `lint_dir`, so a refused line reaches the spec's author as "fails task-lint" with the line. The rule reads only the
   lines and the tests they name: a test file under the manifest's allowed paths that no line names is never refused
   (the shipped example and the kit's spec fixtures keep passing), and a spec with no `## Acceptance` section is read
   as today. `skills/flow/spec.md` says acceptance lines go under `## Acceptance`, one `- ` line each, so the rule has
   something to read; KI-12 is narrowed by this, never lifted: the row says what a plan line still proves (nothing).
4. Plan side (a note, behind a setting): `plan.task_problems` calls `decider.problem` after `unseen` for each line and
   puts the sentence in `notes` (the page's notes, as the map's counts go). The setting `plan_acceptance` is `note`
   by default in 0.9.3 and `refuse` when the owner chooses it; with `refuse` the sentence is a problem. A line on main
   with the same text is never refused (the queue's `plan_in_use_problems` runs `plan.check` on main every pass), so
   `refuse` is read as new lines only.
5. Every refusing sentence adds: "an acceptance line changed on a task with an open card reopens that card once". A
   change to a line does reopen it (`task:acceptance` is in the requirement signature, `plan.TASK_FIELDS`); the owner
   is told before, not after.
6. `skills/flow/spec.md` and `plan-intake.md` say the same sentence; their line limits are at their ceilings, so the
   sentence replaces a line. Data: no new field; the only new name is the setting (core `common.DEFAULTS`).

### Search for the same fault elsewhere
Query: `grep -rn "acceptance\|isdigit\|WEAK\|unseen" scripts/` and a read of every hit.
- `plan.unseen` (`plan.py`): the fault itself. Fixed by the design: the verb rule stays as the first, readable check.
- `tasks.risky_section_problems`: same fault (a section passes if it holds text). Not lifted here: its sections are
  prose by design. Named in "not covered".
- `mergejob.spec_code_problems` and `without_acceptance`: not the fault; they judge tests by running them and by where
  they sit.
- `reporting/pagesays.WEAK`: not the fault; it names evidence classes the kit already knows.
- `sfk/evidence.py` and `adoption/adopt.evidence_class`: classify a command, not a line; `decider` reuses
  `command_words` and does not duplicate them.
- `skills/flow/spec-approve.md`: asks a person "is each acceptance line decidable by a machine?"; not a check, stays
  as the owner side of the same rule.

### Acceptance tests (`tests/test_q092_limits.py`)
- Fail today: `test_a_plan_line_that_names_nothing_that_decides_it_is_a_note_with_its_line_and_the_plan_still_passes`,
  `test_with_the_setting_on_refuse_the_same_line_is_refused_naming_the_line`,
  `test_a_spec_line_that_names_nothing_is_refused_with_its_line`,
  `test_a_spec_line_that_names_a_test_the_spec_does_not_hold_is_refused`.
- Controls: a plan line that names its test passes with no note; "the page looks fine" is still refused by the
  readable rule; a spec whose lines name a test it holds or a command passes.
- The build adds, with the change: the whole first day (the kit's walks) passes with the setting at its default, a
  landed plan on main whose lines pass today is not refused at upgrade (the queue test of `plan_in_use_problems`), and
  the sentence of a refusal says that editing the line reopens an open card.

### Not covered
Naming a test path in a plan proves nothing on the plan side: the test may not exist yet and the plan side is a note,
not a refusal (the known-issues row says so). A line that names a test that does not run the thing it claims; a command
in backticks that decides nothing (`true`); a decider that is real but weak. The line names a decider, it does not prove the decider is good (the spec gate's
running of the tests and the hidden-proof checks do that).

### Lines
Core: about 30 (the calls in `plan.task_problems` and `tasks.lint_dir`, the setting). Package: about 70
(`plandecide/decider.py`) and about 15 (`plandecide/placeholder.py`, shared with track C).

## KI-41: each row of a table is its own requirement

### What is wrong today
`requirement_ids.parts` (`scripts/planning/requirement_ids.py`) collects the lines that start with `|` and `close()`
emits one unit, the rows joined by ` ; `. One PRD line holds the whole table, so an edit to any row changes the
line's hash, and every card that serves it reopens at its next look (`plan.requirement_signature`, stored once as
`state['req_sig']` at `runner.py:701`, compared by `flow.requirements_changed`, reopened by `flow.reopen`).
Reproduced: a spec with a three-row table gives one PRD line, `R-3: | Tier | Discount | ; | Gold | 5% | ; ...`; editing
the Silver row prints `R-3 changed` and rewrites the whole line. `tests/test_w21_ids_unplaced.py` pins the one-unit
behaviour and changes with the build (its owner is this track).

### Design
1. In `parts`, a table closes into one unit for each row after the header and the rule line: the text is
   `<header cells> : <row cells>` written as `Tier: Silver | Discount: 2%`, so a row is read alone and still says what
   its cells are. The anchor is `Heading > Path #N` as for any unit (N counts units, so a row is a unit). The header
   row is never a requirement. A table of one column, or with no rule line, keeps today's one unit.
2. Identity per row: `assign` already matches by `digest(text)` first, then by anchor. A row's text carries its header,
   so editing a cell changes its digest and it matches by anchor (`changed`); inserting a row in front shifts the
   anchors after it but each unedited row still matches by digest (the test `a_row_put_first` pins this); a row put
   back to an old text is a new id, never a reused one (ids are never reused).
3. Migration, the part that must not reopen cards or stop the plan check. Revised: running the real plan functions on
   an upgraded state showed two stops, `coverage_problems` refusing the new row ids ("has no task") and, after a row
   edit, `task_problems` refusing a wave that still cites a retired legacy id; both stop the queue through
   `queue.plan_in_use_problems`. So the migration is in the plan check too (core, `plan.py`). A sidecar written by
   today's code holds the table as one unit with its id, the row-joined text and a hash. On the first `plan ids` run
   over a document whose sidecar holds a whole-table unit:
   - the old unit stays: same id, same PRD line (byte for byte), its sidecar entry gains `"legacy_table": true` and
     `"rows": [<row ids>]`; the signature of every card that serves it is unchanged, so nothing reopens at upgrade;
   - the row units are new ids, appended, and each PRD line ends `(spec: ...; row of R-3)`: the mark the plan check
     reads (no sidecar read in `coverage_problems`);
   - `plan.coverage_problems` counts a row as served when the unit it is a row of is live and served; a trace entry of
     the legacy unit covers its rows (`trace.problems` does not ask for a row's own entry while the legacy unit is
     live). The rows are named in the tasks when the owner next replans;
   - a row edit reopens the legacy unit's cards once: the card's signature is read from the PRD LINE
     (`plan.changed_requirements`, `plan.requirement_signature`), so a legacy line frozen for ever would miss the edit
     silently, worse than today. So the line is frozen only until the first row edit; at that edit, `plan ids`
     rewrites the legacy line in the SAME plan change with a counter in its `(spec: ...)` tail (`; edits 1`, then
     `edits 2` at the next row edit, as every table edit reopens today), which changes its hash and gives exactly one
     reopen; the card keeps the new signature and a second pass changes nothing. The line is not read from the sidecar
     (that would change every legacy unit's signature at upgrade and reopen every table's cards). The legacy unit is
     retired only in a plan change that also rewrites the tasks citing it, so a retired id is never cited by a wave:
     retirement gives one reopen, not also "no longer assigned";
   - while a legacy unit is live and its table has rows, `plan check` says once, as a note: `R-3 was split into R-6 to
     R-9: name them when you next replan`; and when the legacy unit is retired but a wave still cites it, the same
     sentence and no refusal.
   An edit counts once for the table, whether it is a row edited, a header or a column changed, or a row added or
   deleted, never once for each row. A hand edit of the document is refused by `functional.problems` until `plan ids` runs
   again (the whole-document hash decides), so the counter can only move through `plan ids`.
   This mirrors track A's `req_sig` version 2 migration (`'_v': '2'`: an entry without `_v` is compared on the keys it
   has and replaced the first time the card is seen with nothing changed). The two migrations touch the same state
   (`req_sig`), so they are built in the order A, then C's goal contract, then Q, and Q's test runs on a state
   written by A's code.
4. `functional.problems` is unchanged (the whole-document hash decides "changed since the ids were made"). The count
   limit `plan_requirements_max` and the owner's "yes" (`planconvert.ids`) read `len(parts)`: a big table raises the
   count, so the build names the new count in the question and the limit's sentence says rows are units.
5. `oldshape.tidy` already turns an old plan's table into one line a row; its copy goes to `plan ids` as lines, not a
   table, so it is unchanged and its tests stay.
6. Data shape: sidecar unit `{id, anchor, hash, retired, text}` plus optional `legacy_table` (bool) and `rows`
   (list of ids). PRD line: `- R-7: Tier: Silver | Discount: 2% (spec: <file> > Pricing > Tiers #3)`. A retired legacy
   unit keeps `R-n (retired)` as for any retired unit.

### Search for the same fault elsewhere
Query: `grep -rn "table\|ROW\|rows" scripts/planning scripts/chatstart scripts/sfk`, read for "a table treated as one
unit".
- `requirement_ids.parts`/`close`: the fault.
- `planconvert.pieces` and `prepare`: an old plan's table already is a line a row (via `oldshape`): not the fault.
- `planconvert.ids` count limit: not the fault, but it changes with the fix (more units): a risk, in the design above.
- `sfk/plan.edited_prd` and `inboxrules`: keep or strip the `(spec:` suffix, indifferent to what a unit is.
- `trace.problems`: a requirement with a `(spec:` mark needs a trace entry; a row requirement needs one each, so a
  table of ten rows needs ten entries: stated in the owner's text, and a row may share one entry's `touches` by
  listing the same path with the same quote.
- `codemap/render.py` tables: output only, not the fault.

### Acceptance tests
- Fail today: `test_a_table_gives_one_requirement_for_each_row_and_none_for_the_header`,
  `test_a_row_edited_changes_that_row_alone`, `test_a_row_put_first_leaves_the_ids_of_the_rows_it_did_not_touch`, and
  through the plan check on an upgraded state (built by hand: the upgrade is the build):
  `test_a_row_of_a_live_served_table_counts_as_served_by_the_tasks_of_the_table`,
  `test_the_queue_pass_on_an_upgraded_main_says_nothing` (through `queue.plan_in_use_problems` on a main that holds it),
  `test_a_retired_table_still_cited_by_a_task_is_a_split_with_one_sentence_and_no_refusal`.
- Controls that pin the mechanism of the reopen (through `plan.requirement_signature` and `flow.requirements_changed`
  on a real repository): a legacy line that changes with the row edit reopens its cards once and a second look changes
  nothing; a frozen legacy line misses the edit (the reason the line is rewritten). The build adds the same on a
  card holding track A's stored version-2 signature.
- Controls: `test_a_table_made_by_the_code_before_the_change_is_left_as_it_is_when_nothing_changed` (the upgrade's
  control: a spec that already has its table's id, run again with no edit, changes no PRD line) and
  `test_the_sentence_beside_a_table_keeps_its_id_when_the_table_is_edited`.
- The build adds: the migration test from a state written by the code before (sidecar and PRD of a whole table, cards
  with a stored `req_sig`): after the upgrade run no card reopens and `plan_in_use_problems` is empty; after one row
  edit the legacy unit is `changed`, its cards reopen once; the plan change that names the rows retires it with the
  tasks; a second run changes nothing.

### Not covered
HTML tables (they fall into the paragraph branch today and stay there); a table whose cells hold a `|` escaped inside a
code span; a row's id when the owner reorders columns (the text changes, so the row is `changed`); wave files that cite
the legacy id keep citing it until replanned (nothing rewrites a plan).

### Lines
Core: about 25 (`plan.coverage_problems` and the split note in `plan.py`; `trace.problems` for the inherited entry);
it was 0 in the first design. Package: about 80 in `plandecide/rows.py` and about 25 in `plandecide/counts.py`, with about 15 lines of calls in
`requirement_ids.py` and `planconvert.py`; the runner's part of the migration is track A's.
The known-issues row after the build says: a table row is a requirement; a table made before the upgrade stays one
requirement until its rows are named in a replan.

## KI-30: where the code map can answer, it answers

### What is wrong today
The design-part check `codemap.design_problems` (`scripts/sfk/codemap.py`) is already half map-based: a path goes
through the map's `matching` and a symbol through the file record. When the symbol is not in the record (top-level
public names only, cut at four hundred), `in_text` takes over: every dot-separated word of the name must be a whole
word anywhere in the file's text on main, comments and strings included. The trace check (`trace.entry_problems`) proves
only that a quoted line is a line of that file; nothing reads the name a line is about, and no separate "legacy
requirement is traced to code" check exists beyond the trace.
Reproduced on a small repository with the map on: `src/billing.py::refund_customer` (the word is only in a comment)
and `::reverse_entry` (only in a string) pass with no note; `::post_entry()` (written with brackets) is refused although
`post_entry` is a name; a Go method `Server.Serve` passes through the words alone, and the output says nothing of it.
A trace entry quoting `# TODO: write refund_customer later` passes.

### Design
1. A lookup order for a symbol `sym` in `path`, `namelookup.resolve(rec, show, sym, path)` in
   `scripts/plandecide/namelookup.py` (package) returning `(answer, how)`; `answer` is `found`, `absent` or `unread`,
   `how` is `map` or `words`. As built (the design's `mapquery.find` step is left out: it reads the same names as the
   record, so it could not answer where the record cannot):
   a. normalise the spelling the way a reader writes it: strip a trailing `()` and, for a dotted name, a leading
      module that is the file's own name (`billing.post_entry` in `billing.py`);
   b. every word of the name is a name in the file's record: `("found", "map")`, no note;
   c. the file is Python and the map read it whole (`how` is `parser`): the record holds top-level classes and
      functions only, so the text is parsed (`ast`) and every word must be a name something binds: a def, a class, an
      import alias, any assignment target (tuple, chained, `for`, `with`, walrus, annotation-only, attribute),
      `except ... as` or `global`. All bound is found; any not bound is `("absent", "map")` and refused with `it is
      named only in a comment or a string, or not at all`. A leading word that is a folder of the path or the file's
      own module is dropped (`pkg.m.CONST` in `pkg/m.py`). A dotted name whose first word is a class of the file is
      looked up in that class and in the classes of the file it inherits from; a base that is not a class of this file (an
      import, an attribute, a call) makes the answer `cannot tell`, never absent; a first word that is not a class is
      looked up file-wide. A text
      that does not parse falls to step d;
   d. any other language, or a record that only counts: the old words-of-the-file test decides,
      `("found"|"absent", "words")`; a found answer adds the note `<part>: "<name>" in <path> was found by the words of
      the file, not by the code map`; a file too large to read is `unread` and says "cannot tell".
   `codemap.design_problems` calls `resolve` in place of `in_text`, which is gone.
2. Trace: a `touches` entry may carry `"symbol": "<name>"`. When it does, `trace.entry_problems` asks
   `names.resolve` for it and refuses what the map says is absent: `requirement R-1: the symbol "<name>" is not a name
   in <path>`. With no symbol the entry is checked as today and `trace_words.summary` says its last line already
   ("a copied line proves the file is real, not that it is the right one") plus: "a quote with no symbol was not checked
   against the map". `trace.problems` already receives `cfg`; `entry_problems` gains `cfg=None`, off when `cfg` is None or
   the map is off (nothing is said then, as `design_problems` does).
3. The wording rule: a check says which one answered. The map's own check says nothing extra (it is the normal path);
   a heuristic answer says so in a note, never in a refusal.
4. Migration: no stored data. A spec already landed whose cited name now reads as absent is a refusal at the next
   `gone_names` pass (it reuses `design_problems`), which sends that card back to the spec step; the rule (d) is built
   to refuse only for a whole record, so the number of landed specs this touches is measured before the build on the
   kit's own tree (the build reports the count; the design expects none).
5. Core: `codemap.design_problems` and `in_text` stay in `scripts/sfk/codemap.py` (core) and call the package; the
   package function takes a `show` reader as an argument so core does not import upward.

### Search for the same fault elsewhere
Query: `grep -rn "git grep\|re.search(r.(\?m)^class\|in_text\|def \(in\|exists\)" scripts/` and the map's `find` callers.
- `codemap.in_text`: the fault; replaced by the order above, kept as the last step.
- `trace.entry_problems` quote check: the same shape (a line by its text); gets the optional symbol.
- `planning/contradiction.py`: already uses `find` for "nothing exists" claims, as a note only; unchanged.
- `hiddenproof/proof.py`, `gates.py`: find a place to plant a fault (and strip comments and strings first): not the
  fault, left alone.
- `chatstart/names.py`, `adoption/adopt.py` `git grep -w`: words, not the identifiers a spec cites; left alone.
- `onboarding/firstrun.py` finds test classes by a regex: a candidate for the map, low value; not changed here and named
  below.

### Acceptance tests
- Fail today: `test_a_name_that_is_only_in_a_comment_is_refused`, `test_a_name_that_is_only_in_a_string_is_refused`,
  `test_a_name_written_with_brackets_is_the_name`, `test_a_name_the_map_cannot_resolve_is_passed_and_the_output_says_the_words_of_the_file_answered`, `test_a_traced_symbol_that_is_only_a_comment_in_the_file_is_refused`.
- Controls: a name the map holds passes with no note; a method of a class in a Python file is found, never absent;
  a name in another file is refused; a traced symbol the map holds
  passes; a trace entry with no symbol still passes.
- The build changes `tests/test_spec_map.py::test_a_name_in_the_file_but_not_in_its_record_is_not_refused` where it
  pins the words-only answer for a plain function: a method, a private helper, a name past the cut, a copy and a
  non-exported name must still pass, with the note.

### Not covered
A name the map has no record for (methods outside one language, private names in languages that record exports, a
language only counted): the words answer and the note says so. A spec's name that exists on main but is the wrong
meaning of the word. The trace's quote still proves the line is in the file, not that it is the right line.

### Lines
Core: about 30 (`codemap.design_problems` calls the new function; `trace.entry_problems` takes `cfg`). Package: about
110 (`plandecide/namelookup.py`) and about 25 in `plandecide/counts.py`.

## Budget (lines)
| | Core | New package `plandecide` | Existing packages |
|---|---|---|---|
| KI-12 | about 30 | `decider` 70, `placeholder` 15 | none |
| KI-41 | about 25 | `rows` 80, `counts` 25 | `planning` +10, `chatstart` +5 |
| KI-30 | about 30 | `namelookup` 110 | `planning` +3 |
| Total | about 85 | about 300 | `planning` +13 of 600 (at 513), `chatstart` +5 of 5,600 (at 5,562) |

## Order, and new modules
The order is A (the `req_sig` version rule), then C (the goal contract and `placeholder.py`), then Q; Q's three issues
are built one at a time, each upload reviewed. The existing `planning` package is at 513 of 600 with other tracks
moving code into it, and `chatstart` is at 5,562 of 5,600, so nothing of size goes into either: all the new code is
in ONE new package, `scripts/plandecide/`, about 300 lines (ceiling to be decided by the maintainers, who land the
scaffold): `decider.py` about 70, `placeholder.py` about 15 (`is_placeholder`, shared with C: whoever lands first
writes it, the other imports it), `namelookup.py` about 110, `rows.py` about 80 (cutting a table into row units, the
`row of` text and the legacy mark), `counts.py` about 25 (the count sentence of `plan ids`, the trace's last owner
line). Growth in the existing packages is a call each: `planning` +13 (about 10 in `requirement_ids.py` calling
`rows.py`, about 3 in `trace_words.py`; 513 to about 526 of 600) and `chatstart` +5 (`planconvert.py` calling
`counts.py`; 5,562 to about 5,567 of 5,600). The ceiling lines of the new package are landed by the coordinator, not by
a builder.

## Overlaps with the other tracks (files)
- `scripts/sfk/plan.py`: KI-12 (`task_problems`) with track C (goal contract, `plan.check`) and track B (the plan
  checks its page names); wave 2 changes `plan.py` too. The KI-12 call is one line next to `unseen`; build it after C's
  `goal_contract_problems` lands so the two sentences are read together, and rebase over wave 2's plan changes.
- `scripts/sfk/runner.py` (`req_sig` at line 701) and `scripts/sfk/flow.py` (`requirements_changed`, `reopen`): track A
  changes the stored signature; Q's KI-41 migration does not touch them but depends on A's `_v` version-2 rule. Order: A
  first.
- `scripts/sfk/tasks.py` (`lint_dir`): KI-12 only; no other track names it.
- `scripts/sfk/codemap.py`, `scripts/sfk/trace.py`: KI-30 only.
- `scripts/planning/requirement_ids.py`, `planconvert.py` (chatstart): KI-41 only.
- `skills/flow/spec.md`, `plan-intake.md`: KI-12 and track C both edit them; both are at their limits, so each change
  replaces a line.
- Tests: `tests/test_plan.py` fixtures (`task()` default line) are shared by about 18 files, KI-12 changes one line.

## What the build must also do
- Remove each `expectedFailure` in the same change that fixes its fault; the three known-issues rows are rewritten by
  the change (what is lifted, what stays "not covered" as above).
- A change note under `changes/` for each issue; a migration tested on a state written by the code before the change
  (KI-41 and the landed plans of KI-12); the count of landed specs and plans the new refusals would touch, measured on
  the kit's own tree, reported before upload.
- Core lines reported before upload; everything movable is in a package.

## The three biggest risks
1. KI-12 refusing the kit's own plans: the rule is a refusal on the spec side only, a note on the plan side by default;
   the whole first day must run before upload.
2. KI-41's migration stopping the plan check, reopening cards, or missing an edit: the legacy line is untouched at
   upgrade, rewritten once with a counter at the first row edit (one reopen, never a silent miss), its rows count as
   served by it, and it retires only with the plan change that rewrites its tasks; this depends on track
   A's `req_sig` version rule being in first.
3. KI-30's rule (d) refusing a real name the map does not record (private or non-exported names): the order refuses only
   when the record is whole for that language; the build measures the landed specs before upload.
