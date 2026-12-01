# Wave 23: libraries, research and deep reading; providers, scanners and rented compute

This is a plan, as of 27 November 2026 and revised on 28 November 2026 after review, for wave 23 of Kilburn's own
build: libraries, research and deep reading, providers, scanners and rented compute; status: planned, nothing built.
It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

This file is the plan of the wave. It has one owner: nobody else edits it. It is made from two reviewed designs on the
branch (`DESIGN-W23-libraries-research-reading.md` and `DESIGN-W23-providers-scanners-compute.md`); where this file
adds a word or a number of its own it says so. Public product names are examples; nothing here is about a private
project.

## Why

The kit knows a project's own files. Four things are missing for a team on a large project. It does not know which
libraries the project leans on, where, and for what, nor that three of them do one job; nothing makes an agent look
for the right existing library, or the right way to use one, before it writes its own. A plan, a task and a spec do
not pass through a stage that starts from numbers, reads the project before the world, asks a second family to argue
against the first, and ends in a decision the checks can hold a spec to. The map says which file imports which, not
who calls what, and little of what a system's jobs read and write. And the infrastructure role of wave 22 speaks to
two providers only, has no security scanner as a gate, and cannot manage compute rented by the hour, which costs money
every minute it lives.

None of this code goes on the branch before the fifth landing is frozen and the owner has decided the core's number
for the sixth (see "The core"). The sixth landing builds in two slices (see "Order").

## Rules that bind every task

Said once here; each task below is read with them.

1 to 7. Wave 22's seven stand: nothing lives in a chat; no agent changes scope; every approval is the owner's record
for one exact item and version; no model name in the core; the core is what decides; a secret never passes through a
chat or a model; every message the owner sees is in plain words.
8. **Each package carries its own `command.py`.** The command line names it and asks it; a package's command is not
written in `commandline/`.
9. **No model run starts under a halt or a pause, the owner's own commands included.** Every new place that starts a
model run (the researcher, the steelman, the spec reviewer's seven questions, the library review, a spike) calls the
core's one check; the list is in "Rulings" 6, and each place has one test through its real entry.
10. **A model's account of the code is shown to roles that write, never to roles that judge.** The research stage
reads the MEASURED library picture and the code index; it is given no analysis paragraph. The test goes through the
real prompt builder (`agents.prompt`), not a layout call.
11. **Nothing of a change runs outside the probed wrapper.** An indexer that builds the project, a scanner that reads
the change's files, a spike's script: each runs inside the same wrapper as the grade, or is refused in words in
practice mode.
12. **A subject's page words live in its own package.** `reporting` gets none of this wave's words.
13. **Untrusted text goes through the core's one fence.** A fetched page, a registry answer, a scanner's report, a
model's research file: fenced and neutralised, never the machine's own mark.
14. **A sentence never promises an action that is not built, or a check the kit cannot make.** The page and every
command say what is, never what "will" be done by a part that does not exist; the cap's destroy sentence is shown only
when the setting that makes it true is on; a held question says "waits for your answer or waiver" until lane D exists,
and the word "research" is used only for what lane D has built; nothing is said about what a model tool costs or about
a subscription's price, only the runs and hours the tool itself reports.
15. **What a model wrote decides nothing.** Only measured facts and the owner's approved records reach a check. A
research file reaches no prompt except the steelman's, inside the fence; a convention made from research is built from
its machine block in fixed kit sentences. Where the kit STRIKES, REFUSES or HOLDS because of what a model's text did
or did not contain (a citation it cannot confirm, a quote not on its page), that decision is the core's, counted as
core.
16. **Nothing is fetched or run at run time that was not pinned at set-up.** Anything a deep-reading pack downloads is
fetched only at set-up, pinned to a version and a checksum the pack states, shown to the owner first; at run time a
missing or mismatching parser or indexer is not fetched and not used, and the map falls back and says so.

Every task: a test through the real entry (the command line, the runner's tick, the merge job's pass, the page) in the
file named in the task (`tests/test_w23_<task>.py`), a removal proof, "demo ok" on the merged tree, and a pass from a
reviewer who is not its builder. A task that adds to the core says what it took out and counts its core lines function
by function before its first push, sending the count to the coordinator. Tests use stand-ins and the in-memory GitHub;
nothing reaches a network; a verdict never depends on what is installed on the machine.

## Order of building and the two slices

Slice one (the sixth landing): lanes A to G below, with the second slice's pieces left out. Slice two, built only
after slice one has run on a real project: R6 (the spike card and its measurement), the deep-reading tiers C3 to C5
and C7 for the languages the spikes approve, and anything the real run shows missing.

0. One owner-decision change, alone: the core's number for the sixth landing and the ceiling lines of the new packages
(see "The core" and "New packages").
1. Lane A (the measured picture), lane E1 (providers), lane F's spikes C9, in parallel: no model; small pack checks
are the only core among them.
2. Lane B (libraries in the flow) after A; lane E2 (compute) and lane E3 (scanners) after E1 and in parallel; lane C
(questions, weights, decisions, the spec's bar) in parallel with them; lane G (the page's pause and halt) after wave
22's controls.
3. Lane D (the research evidence), after the model-written guards of wave 22 exist and after lane C's question holds;
lane F's C1, C2, C6, C8.
4. Lane E4 (joins and the demo step), after E2 and E3 and wave 22's managing layer; lane F's C3, C4, C5, C7 as the
spikes allow.
5. The real run last (L9b, C10, and what only a real account shows).

## Lanes, and where they may collide

A lane is a set of tasks one builder can build in one worktree, with its own package and its own new core module where
it needs one. Deciding code goes in a NEW core module per lane (so two builders never edit the same core file), with a
hook of a few lines in the shared files. The new core modules: `sfk/libraryrules.py` (B), `sfk/questions.py`,
`sfk/weights.py`, `sfk/decisionrecords.py`, `sfk/specbar.py` (C), `sfk/citations.py` and `sfk/optionrules.py` (D),
`sfk/providerrules.py` (E1), `sfk/computerules.py` (E2), `sfk/scanrules.py` (E3), `sfk/calledges.py` (F). The shared
files, and who touches them when:

- `sfk/common.py` (settings rows, the roles and jobs table): one builder adds ALL of the wave's settings rows and role
  rows in one first change, listed in the lanes below; others rebase on it.
- `sfk/plan.py` (the plan check), `sfk/mergejob.py` (grade), `sfk/pack.py` (pack checks): each lane adds its hook as a
  call to its own core module; a hook is at most a few lines. Order of landing for these three files: B, then C, then
  D, then E (compute, scanners), then F.
- `teampack/reader.py` (`OWNERS`): one line per new pack part (providers, libraries, frameworks, readerpack); each
  part's reader is an owner module in its own package, so `teampack` (31 lines of room) grows by about 16.
- `commandline/parser.py` `PACKAGES`: one name per new package, added by the lane that opens the package.
- `tests/test_what_the_core_calls.py` (the table of names the core takes from a package beside it): each lane adds its
  rows in a block of its own at the end of the table.
- `CONTRIBUTING.md` (decision lines), `docs/MODULES.md` (rows), `tests/test_ceilings.py`: the coordinator writes the
  ceiling lines in step 0; each lane writes its own MODULES.md rows in a paragraph of its own.
- `management/` (roster, controls, hand-over), `inbox/`, `prompting/`: lanes E4, G, B and F each touch their own files
  only; `prompting/` is touched by lane B (the "Libraries" section) and lane F (the job slice): two functions in two
  files.

## New packages and their first ceilings

Counts are mine, from the designs, by function; each is to be recounted by its builder. The first number is decided at
the package's first landing and may be raised before it lands only by a second line, as wave 22 did. Estimates in the
designs are shown beside mine.

| Package | Holds | Designs said | My count | First ceiling |
|---|---|---|---|---|
| `libraries` | manifests, import-to-package mapping, groups, framework parts, the library review, page words, `libs` command | 800 to 1,000 | about 1,350 | 1,400 |
| `research` | the researcher, the verifier (fetching and reading registries, papers, repositories), the stage's output check, the steelman, decision records' writer, the reviewer's questions, the spike (slice two), `research` and `libs verify` commands | 900 to 1,100 | about 1,650 (slice one) + 250 (slice two) | 1,700, raised by a line when R6 lands |
| `deepread` | edge store and calls by name, the syntax reader's runner, the index importers, jobs, tiers, `index` and `map callers` commands | 1,000 to 1,500 | about 1,450 | 1,500 |
| `providers` | provider part reader and change list, the shipped parts (data), words | not counted (the design grew `infra` by 500) | about 410 | 500 |
| `compute` | desired state, diff, ceilings' words, labels, read-back, kill switch, cap policy, status command | about 600 | about 700 | 800 |
| `scanners` | report reading, baseline fingerprints, plain words, the scan phase's words, command | about 450 | about 490 | 600 |

Existing packages and their room, as measured on 28 November 2026 at 85cad42e and **recounted at the freeze of the
fifth landing** (what follows is a list to be redone then, not a promise). Each is ceiling / count / room, the ceiling
being the one main states for the fifth landing only by the owner's decisions of 27 November 2026: `adoption`
1,700/1,599/101; `codemap` 2,800/2,715/85; `readers` 1,700/1,603/97; `reporting` 2,100/2,006/94; `maintainers`
250/250/0; `commandline` 500/495/5; `kitkeeping` 700/693/7; `planning` 500/489/11; `onboarding` 3,400/3,400/0;
`mapquery` 500/484/16; `teampack` 700/669/31; `pace` 200/152/48; `prompting` 500/438/62; `circling` 200/140/60;
`modelchoice` 300/232/68; `analysis` 1,000/933/67; `management` 1,100/925/175; `infra` 1,200/933/267; `inbox`
1,200/580/620. The core: 22,900/22,520/380 (the 22,900 is for the fifth landing only). The release that follows the
freeze lowers every ceiling to what its folder then holds, rounded up to the next hundred, so whatever this list
shows, the room of every folder at the sixth landing is BELOW 100 lines unless the owner states a raised ceiling; each
lane recounts the room of the folders it grows when it starts. Consequences, said per task below:
- Nothing in this wave grows `adoption`, `codemap`, `readers`, `reporting`, `maintainers` or `onboarding`. The edge
  store lives in `deepread`, tied to the commit as the analysis paragraphs are; Python's calls by name are read in
  `deepread` by the standard library's parser, not in `readers`; `map callers` is `deepread`'s own command, not
  `mapquery`'s. `onboarding` has NO room today: the library review's one offer (L3b) is therefore made on the page and
  by `factory libs show`, not by set-up or adoption; if the owner wants the offer in set-up, that needs an owner's
  ceiling line for `onboarding` (about 6 lines), and L3b says so.
- `teampack` grows by the four `OWNERS` lines (about 16); the CHECKS and PROOFS of the new parts are core, in
  `sfk/pack.py`, as the profile's are.
- `prompting` grows by about 60 (the "Libraries" section 45, the job slice 15): it ends at its ceiling to within 2
  lines if its ceiling is its count rounded up; say so before it lands.
- `management` would grow by about 108 as first drafted, which is more than the below-100 room the release leaves it.
  So the words of compute's roster, hand-over and digest lines are drawn by `compute` (a subject's own page words,
  rule 12) and `management` takes only hooks: P5a +2, P7 +8 (a control record of the same kind), P9 +4, P15 +20
  (hand-over hooks), H1 +20 (the page's pause and halt): about +54. `compute` grows by the words (about +60: 760 of
  its first ceiling of 800). `inbox` by about 25 (one kind); `infra` by about 30; `modelchoice` by about 12;
  `analysis` by about 10: all fit under a below-100 room, each recounted at its lane's start.

## The core

The designs counted about 110 core lines for the whole wave (L 20, R 20, P 40, C 25). Counted by function, as the
wave-22 reviewers did (every function that reads a state and then refuses, admits, lifts or lands, every decision that
strikes or holds because of what a model's text contained, and every place that starts a process or a model run), it
is ONE set of numbers, below. A function that only READS (a parser of fields that the refusals then use, a sum, a list
the pack extends, a rate that is only shown) is not counted; the refusal that uses it is. Wave 22 taught that a
builder's count is low (the inbox: planned 29, needed about 210); these are mine and may still be low where a task
parses a model's answer.

| Lane | What decides in it | Designs counted | By function |
|---|---|---|---|
| A (picture) | the checks and proofs of two pack parts, one page hook | 0 | 66 |
| B (libraries in the flow) | the convention block's reader, the manifest diff, the plan field, two hooks | 12 | 123 |
| C (questions, weights, decisions, the spec's bar) | question holds and waivers, the weights, figure sources, decision records, the deterministic refusals of R9 | 28 | 582 |
| D (research evidence) | two kinds of change admitted, the landing-side shape check, the option arithmetic, the strike of a citation, the refusal of a proposal's quote, source age, press-to-change, the steelman's finding, the spec reviewer's findings | 12 | 401 (+45 in slice two) |
| E (providers, compute, scanners, joins) | the provider part's check and proof, the second yes, where a part may run, the compute file's check, plan hash approval, ceilings, apply gate and read-back, destroy gate, kill switch, cap policy, scanner profile and baseline, the scan phase and its network rule, promotion gate, joins | 40 | 833 |
| F (deep reading) | edges in the affected-tests rule and the tier boxes in slice one; in slice two the syntax reader's use and checksum, the pack part's check, the index import's narrowing and the sandbox-only gate | 25 | 85 (+150 in slice two: C3 70, C4 80) |
| G (the page's pause and halt) | the press that adds a hold | 0 | 30 |
| Whole slice one | | about 110 | about 2,120 (plus or minus 150); slice two adds about 195 (R6 45, C3 70, C4 80) |

The core's room at the freeze of the fifth landing will be below 100 lines (the release lowers the ceiling to the
count, rounded up), so the room of this wave is what the owner states in a `Ceiling raised` line before step 0. The
owner decides which course. Each course states its limit as a FORMULA on **C5, the core's count at the freeze of the
fifth landing**, so that it cannot go stale: limit = C5 plus the count of the course times 1.15 (the margin for counts
that run low, as wave 22 showed), rounded up to the next hundred; for the whole slice, C5 plus the count plus 300.
WORKED EXAMPLE, with a count named only as an example and not as a forecast: if the core holds 22,600 at the freeze,
course (i) is 22,600 + 690 x 1.15 = 22,600 + 794 = 23,394, so a limit of 23,400; course (ii) is 22,600 + 1,073 x 1.15
= 22,600 + 1,234 = 23,834, so 23,900; course (iii) is 22,600 + 2,120 + 300 = 25,020, so 25,100.

- **Course (i), the money-safe cut, about 690 lines; limit = C5 + 690 x 1.15, rounded up to the next hundred.** It is
  whole: E1 (P1a, P1c, P1b), E2 (P2, P3, P4, P5a, P5b, P7), E3 (P10, P11, P12, P14). It is not cut smaller because
  each smaller cut leaves a hole: P5's apply checks the approved plan's hash (P3); P2 keeps a planted fragment out of
  a command; P10 without P11 is a wall (every old finding blocks every landing); P12 without P14 shows a scanner's
  text unfenced. It does not include the unplanned machine's destroy button (P6), the cap policy (P8), the container
  scan on promotion (P13) or the joins (P15): the kit then destroys nothing on its own and says so.
- **Course (ii), course (i) and lanes A, B, L4a and R1, about 1,070 lines (1,073 by function); limit = C5 + 1,073 x
  1.15, rounded up to the next hundred.** Whole in code, not in words: without lane D a question raised by R1's
  signals or by L4a can only be lifted by the owner's waiver, so every page and plan-check sentence in this course
  says "waits for your answer or waiver", never "research" (rule 14).
- **Course (iii), the whole slice one, about 2,120 lines; limit = C5 + 2,120 + 300, rounded up to the next hundred.**
  It adds lane C's decisions and the spec's bar, lane D, the rest of lane E, lane F's slice-one part (the spikes, C1,
  C2, C6, C8) and lane G. Slice two (R6 45, C3 70, C4 80: about 195) is a later line of its own.

Lane G (30 lines) may be added to any course. Beside-the-core code is not touched by the choice. This file does not
pick; it says what each costs.

## Rulings (from the coordinator, on the open points of the first draft) and what is still the owner's

1. **The core's number** for the sixth landing is the owner's (above).
2. **C9's spikes need R6, which is slice two.** Ruled: they are plain tasks the owner opens, their figures marked
"measured here". Not blocked.
3. **How a fixed finding leaves the baseline (P11).** Ruled: a deletion-only baseline change needs no owner's record
PROVIDED the merge job checks that it is a pure deletion (every line removed, none added or edited); any addition is
the owner's change. Counted in P11. The owner is told.
4. **The scan phase and rule 11 (P12).** Agreed: the scan runs inside the probed wrapper, the token is in that phase's
environment only, and the network rule is checked where the probe can read it (P12). The infrastructure apply of wave
22 stays as that wave ruled; the compute apply runs only the kit's own filled templates, never a change's code.
5. **`full` tasks and wave 22's guards.** Agreed: the research stage starts only after the question holds (L4a) and
the model-written guards of wave 22 are on the branch (step 3).
6. **Every place that starts a model run, for rule 9.** Agreed: the researcher (L4b), the steelman (R5), the spec
reviewer's seven questions (R9r), the library review (L3b), a spike (R6); the analysis's own is already checked. Each
calls the core's one halt-and-pause check, with one test per place through its real entry (L3b's review counts as a
place).
7. **R4's output check is the landing's.** Ruled core: the evaluator and its checks are core (about 130), in
`sfk/optionrules.py`.
8. **R5 and rule 10.** Agreed: the steelman reads the research answer and the verified sources; the answer pastes the
measured library picture and nothing a model wrote about the code. The test goes through the real prompt builder
(`agents.prompt`) and proves no analysis paragraph reaches that prompt.
9. **The fifth landing's ruling on updates, carried into the provider parts (P1a, P1c).** An UPDATE of a listed
data-store type that touches a risky attribute needs the second yes and the page names the attributes; an unknown type
that is updated needs the owner's attention.

**Review.** This plan was reviewed (reviewer 1, verdict CHANGES on 28 November 2026); all five changes were adopted,
and the numbers, the splits and the rulings above are the result.

## Tasks

### Lane A: the measured library picture (package `libraries`; no model; one builder)

- **W23-L1. The manifests.** `factory libs show [--at <commit>]` reads, from git's objects at one commit (never the
  working tree), each manifest of the project and, where a lock file is beside it, the locked version: package.json
  with its lock files, pyproject.toml, requirements*.txt, Pipfile, poetry.lock, pom.xml, build.gradle(.kts),
  build.sbt, go.mod and go.sum, Cargo.toml and Cargo.lock. Per declared package: ecosystem, name, version or range as
  declared, locked version, direct or transitive (only where the lock says), the manifest and line. Kept in
  `.factory/state/libraries/<commit>/`, never landed; the same commit gives the same bytes. The TOML files are read by
  a small hand reader (Python 3.9 has no `tomllib`) that fails closed: a construct it does not handle inside a
  dependency table makes the WHOLE file "cannot read", never a partial list. Build scripts are never run: a version
  held in a variable is "not stated". Test (`tests/test_w23_l1.py`): a fixture project per ecosystem with a known
  answer; an unreadable manifest listed with the reason; a vendored folder's manifest left out; marker strings and
  brackets in comments do not confuse the reader. Removal proof: drop the lock-file read and the locked version
  disappears. Depends on: nothing. Core: none (the core takes `libraries.picture`'s names as rows of "reads"). Grows:
  nothing.
- **W23-L2. Use, by area.** Joins L1 to the map: per area, which declared packages its files import, how many files
  and how many lines of code, as counts and a share. An import maps to its package FIRST from the build's resolved
  classpath where the build tool can list it, ELSE from an alias table in the pack, ELSE "unknown" ("classpath not
  read" shown when no build has run). The undeclared list is split in four classes and only the last is a finding:
  standard library (lists the kit ships per runtime; the floor is 3.9 so there is no `sys.stdlib_module_names`),
  transitive (the lock names it), project alias (tsconfig `paths`, a source root, a workspace package), unknown. A
  declared package no file imports is a question, not waste. Test (`tests/test_w23_l2.py`): a fixture per ecosystem;
  the alias table moves `yaml` to `PyYAML`; a namespace package is not normalised away; a package imported in two
  areas is counted in both. Removal proof: drop the prefix rule and the Spark imports become undeclared. Depends on:
  L1. Core: none. Grows: nothing.
- **W23-L3. Overlap, only where it can be known.** A pack part `libraries/<group>.json` (`job` and `packages`), a
  curated list the owner approves; the kit ships none of its own opinions. The picture then says, measured, "three
  packages of the group graphs are declared and used by these areas"; where no group names them it says it does not
  know. Test (`tests/test_w23_l3.py`): a group of three declared packages gives the sentence with the right areas; a
  package in no group is silent; a group of one is silent; a bad part is refused by `factory pack check`. Removal
  proof: ignore the group and the sentence goes. Depends on: L2. Core: `libraries_check` (limits, shape, packages are
  strings), about 15, in `sfk/pack.py`; the part's reader is an owner module in `libraries`. Grows: `teampack` +4 (one
  `OWNERS` line and its table row).
- **W23-L7. Framework knowledge as a pack part.** `frameworks/<name>.json`: `detect`, `reads` and `writes` (patterns
  over a code file's text, each with a kind: path, table, topic, and the capture group of the name), `tests`,
  `servers`. Shipped examples for data processing: Spark (batch reads and writes by literal path or table) and Flink
  (sources and sinks by literal). The map's slice and `plan brief` say "this area is a Spark job: reads <path>
  (file:line), writes <table> (file:line)" as measured text. What a rule can read: a literal in the call. What it
  cannot, said as "reads or writes something the reader cannot name (file:line)": a name in a variable or
  configuration, a query built at run time, a job in a notebook or a DSL file the reader does not know. Test
  (`tests/test_w23_l7.py`): a fixture job with literal paths gives the right reads and writes with lines; a path from
  a variable is "cannot name"; a part with a bad pattern is refused by `pack check`; the shipped examples pass their
  own fixtures. Removal proof: each pattern removed loses its line. Depends on: the map (exists). Core:
  `frameworks_check` (limits, each pattern compiles, capture group exists, kinds known) 25, `frameworks_prove` (the
  shipped fixtures read right) 20; 45, in `sfk/pack.py`. Grows: `teampack` +4.
- **W23-L9a. The page lines.** `factory libs` and the page: counts of declared and undeclared packages, groups with
  more than one member, data jobs found; the words live in `libraries/page.py`. Test (`tests/test_w23_l9a.py`) through
  the page. Removal proof: the hook removed drops the lines. Depends on: L1 to L3, L7. Core: one hook that draws, 6.
  Grows: nothing.

### Lane B: the libraries in the flow (core hooks; one builder; after lane A)

- **W23-L8. How it reaches the flow.** (a) The agent's prompt gets a "Libraries" section: the packages its area
  imports, by use, the approved conventions that apply to it, and for a data job its reads and writes, labelled
  measured or approved. (b) The PLAN check: a task may carry a `libraries` list; one the project does not declare gets
  "the project does not declare X: adding it needs a decision"; a task for a job a convention settles that names a
  retired package is refused naming the convention. (c) The SPEC check and the MERGE JOB read the manifests' diff
  between main and the change (L1 on both sides): a package ADDED that a convention retires, or that joins a curated
  group an approved `use:` already covers, is refused naming the convention; a package added with no convention is let
  through and put on the page as "new dependency: name version, licence as declared"; a version bump is not "adding".
  Only measured facts and owner-approved conventions decide; a research file never does. Tests, four files:
  `tests/test_w23_l8_prompt.py` (the section reaches the real prompt builder, `agents.prompt`, labelled measured or
  approved), `tests/test_w23_l8_plan.py` (the plan check's field and refusal), `tests/test_w23_l8_spec.py` (the spec
  check's diff), `tests/test_w23_l8_merge.py` (the real merge job's grade on a change that adds a retired package:
  refused naming the convention and its date; the same change before the convention is approved: let through and
  noted; a bump is not adding). Removal proof: the diff check removed lets the retired package land. Depends on: L1,
  L3 (the groups); L6 for the conventions it reads (until L6 lands a convention written by the owner in a pack
  serves). Core, in `sfk/libraryrules.py`: `convention_block` (reads a convention's first block: use, retire, for,
  decided, research id; refuses a block it cannot read) 25; `manifest_added` (L1 on two commits: what was added, bumps
  excluded) 20; `library_refusals` (retired set; group already covered by a `use:`) 35; `task_library_problems` (the
  plan check's field) 25; the two hooks in the spec check and the merge job 12; settings rows (libraries on or off,
  registry hosts) 6; about 123. Grows: `prompting` +45 (the section).

### Lane C: questions, weights, decisions and the spec's bar (the core-heavy lane; new core modules `sfk/questions.py`, `sfk/weights.py`, `sfk/decisionrecords.py`, `sfk/specbar.py`; one builder per module, in that order)

- **W23-L4a. How a question is raised, and what waits.** The planner (while it cuts tasks) or the spec writer names an
  open choice as a line `Question: library: <the question>` or `Question: design: <the question>`; the owner's
  `factory libs ask "<question>"` and the library review raise the same line. The plan check lists every open
  question; a TASK THAT RAISED ONE WAITS until the question is answered (the research change approved and its
  convention landed) or waived by the owner on the page (a waiver is recorded with who and when and the task then goes
  on with no convention); the other tasks of the plan are approved. A spec naming an open question is held the same
  way. Beyond `research_questions_per_plan` the excess are listed and wait, never silently waived. Until lane D is
  built every sentence says "waits for your answer or waiver" (rule 14). Test (`tests/test_w23_l4a.py`) through the
  plan check and the page: a plan with one open question approves the other tasks and holds that one; a waiver lifts
  it and is recorded; an eleventh question beyond the ceiling waits and is listed; the held sentence says "your answer
  or waiver" and not "research". Removal proof: the hold removed approves the task with the question open. Depends on:
  nothing of this wave; wave 22's approvals. Core, `sfk/questions.py`: `question_lines` (reads the plan's text, takes
  the lines, refuses a malformed one) 15; `question_holds` (which tasks wait, the excess listed) 30; `waiver_ok` (an
  owner's record with who and when, for this exact question) 20; the spec held the same way 10; the model-run check of
  rule 9 for the researcher's start 8; settings rows 6; about 89. Grows: `modelchoice` +6 (the researcher's level).
- **W23-R1. When a design question is raised, in proportion.** Every task carries `design: none | light | full` with a
  one-line reason, written by the planner and held by the plan check against MEASURED weights, so it cannot be lowered
  to get through. At least `light`: more than N lines of existing code changed across more than one area (the map's
  count) or a package added. At least `full`: the trace says `nothing_exists` for a requirement, or the requirement
  names scale (a number with a unit of rate, volume or latency, from a list of patterns that is data the owner can
  extend in a pack), or the risk policy marks the task risky, or the task touches a data job (L7). Lines are summed
  per requirement and per area within a wave (a sum that only feeds the weights), so splitting lowers nothing; scale
  words are read from the owner's own original words (the functional specification kept whole), and any scale number
  stated in the constraints block forces `full`; the kit raises the question itself on deterministic signals (a new
  package in the diff that no convention or decision covers, a data job touched, nothing existing, a new area or
  module under `full` weights) so an agent's silence avoids nothing; the page shows the waiver rate and a rate above
  the setting `waiver_rate_flag` (starting at one half; the owner's to change) is itself a finding. Until lane D is
  built the held sentence says "waits for your answer or waiver". Test (`tests/test_w23_r1.py`) through the plan
  check: a task marked `none` that the weights say is `full` is refused naming the weight; `nothing_exists` forces
  `full`; a scale word forces `full`; two tasks that split one change are summed; a trivial task raises no question;
  the rate flag follows the setting. Removal proof: the weight removed lets the lowered mark through. Depends on: L4a,
  L7 (data jobs). Core, `sfk/weights.py`: `design_weights` 45; `raise_by_signals` 35; `plan_check_design` (refuses a
  lowered mark, naming the weight) 15; `research_questions_per_plan` and its settings row 8; the settings row for
  `waiver_rate_flag` 2; about 105. (The sum per requirement and area, the pack's scale patterns and the rate shown are
  read-only helpers and are not counted.) Grows: nothing.
- **W23-R2. The inputs, in numbers, before any option.** Each design question starts with a constraints block the kit
  assembles and the owner completes: data size, memory, latency or throughput, growth, how bad a failure is, the
  machine, the people who run it. What the kit can measure it fills from the code index and marks `measured`; the rest
  is `stated by the owner` or `not stated`; "not stated" is a batched question to the owner, and a `full` question is
  not worked on until the figures that decide it are given or waived (a waiver writes the defaults into the block). A
  number with no owner statement and no measurement is struck. Test (`tests/test_w23_r2.py`): an unstated memory limit
  puts a question on the page and holds the work; a number the researcher adds with no source is refused. Removal
  proof: the source check removed keeps an invented number. Depends on: R1. Core, in `sfk/questions.py`:
  `figure_sources` (each number has a source or is struck) 35; `held_until_figures` (hold, lift on figures or a
  waiver, defaults written) 25; about 60. Grows: `analysis` +10 (the measured fills when the analysis is on).
- **W23-R7. The decision, enforced where it can be.** The owner approves the answer (or one option, or a changed one);
  the kit opens a design decision change `docs/design/<id>.md` with a machine block: `decision`, `applies to` (paths
  or task ids), `requires`, `forbids`, `numbers`, `evidence` (ids), `decided`, `reopen: only with new evidence`. The
  checks hold what text can show: the manifest diff (L8) refuses a forbidden or retired package; the spec check
  refuses a `full` task's spec that lacks `decision: <id>` or whose structured `approach:` field names a forbidden
  term (spec words are held only in that field, never in free prose); the plan check refuses a task that overlaps a
  decision's paths without citing it; each plan check notes "decision D applies to nothing on main" (a note, not a
  refusal). What they cannot hold (whether an approach really is the decided algorithm) is put to the spec reviewer as
  a stated question and shown as a model's judgement, never a gate. A decision is reopened only by a new question that
  cites the old id and carries evidence not in the old block; the old one stays in force until the new one is
  approved. Test (`tests/test_w23_r7.py`) through the real plan check, spec check and merge job: each refusal; a
  reopen with no new evidence refused; an approved reopen keeps the old block in history. Removal proof: each refusal
  removed. Depends on: L8 (the manifest diff), R2, R4. Core, `sfk/decisionrecords.py`: `decision_block` (parse, refuse
  what it cannot read) 40; `plan_overlap` 30; `spec_decision` (full needs `decision:`; `approach:` against `forbids`)
  40; `reopen` (new evidence ids, old in force) 30; the `forbids` share of the manifest diff 15; the kind of change
  `docs/design/*.md` admitted (that path only, approval required) 25; settings 6; about 186. Grows: nothing.
  (`W23-R7b`, emitting a decision's rule in the form a project's own linter reads, is not built in this wave.)
- **W23-R8. Cost, limits, and what the kit says honestly.** A `full` question costs one researcher run, one steelman
  run, at most one revision, the verifier's public reads, optionally one spike. Bounded by the analysis's per-day cap
  (wave 22) and the per-plan ceiling; before starting, the stage tells the owner how many full questions the plan
  raises and how many runs and hours that is AS THE MODEL TOOL REPORTS THEM; it says nothing about money or a
  subscription's price, which the kit cannot check; the owner may waive or defer any. The kit says plainly, wherever
  the stage is shown: no process makes a spec beyond doubt; verified means the source exists and says the quoted
  words, not that it supports the conclusion. Test (`tests/test_w23_r8.py`) through the pass: the cap reached holds
  the next run and says so; the pre-start sentence names the number of questions, runs and hours the tool reports and
  contains no price. Removal proof: the cap check removed starts a run past it. Depends on: R1. Core: the cap and
  ceiling check at each run's start (a call to the existing cap plus the per-plan count) 25. Grows: nothing.
- **W23-R9d. The spec's bar, the deterministic part.** A spec that asserts scale, speed, memory or growth in words
  with NO number next to it from the constraints block is refused naming (c); a spec that adds a technique, library or
  structure that the decision record and the library picture do not hold, with no baseline (a named alternative and a
  number or a citation), is refused naming (b); a `full` spec with no "what breaks first" is refused naming (f). In
  proportion: `full` answers all seven questions; `light` answers (a), (c), (f), (g); `none` answers (a), (c), (g);
  the refusals hold for `full` and are notes elsewhere. The structured fields `scale:`, `breaks first:` and
  `approach:` are read by one small reader that the refusals use (the reader alone is not counted). Test
  (`tests/test_w23_r9d.py`) through the real spec check: "scales to millions of rows" with no number is refused naming
  (c) when `full` and noted when `none`; a graph library added with no baseline is refused naming (b); a `full` spec
  with no breaks-first is refused naming (f). Removal proof: each refusal removed. Depends on: R1, R2, R7. Core,
  `sfk/specbar.py`: `scale_without_number` 50; `technique_without_baseline` 40; `breaks_first_missing` 12;
  `proportion_by_design` 15; about 117. Grows: nothing.

### Lane D: the research evidence (package `research`, plus `libraries` for L3b; model-written text: after lane C's holds and wave 22's guards)

Two core modules hold what lane D DECIDES: `sfk/citations.py` (a citation struck, a proposal's quote refused, a source
too young) and `sfk/optionrules.py` (the options' arithmetic and the recommendation's check). What lane D FETCHES and
READS stays in `research`.

- **W23-L4b. The researcher role and its one file.** A role `researcher` and job `research` (side and model chosen
  like any job; nothing pays for an API; the model tool's own web reading is used; the kit fetches no page for it). It
  writes ONE file through the door of the lessons change: a pull request `docs/research/<question-id>.md` the owner
  approves: the question; the library picture and the constraints block, pasted from the kit's own output; each option
  as `{package, version, licence, last release, source page, the date read, one quoted line}`; a recommendation; what
  it could not find. The file starts with the label "written by a model; evidence, not a decision". Test
  (`tests/test_w23_l4b.py`) with a stand-in tool: a well-formed answer opens the change; an option with no source or
  no quote is refused; the answer cannot carry a secret (the scan every outgoing text passes); the role has no write
  access to the pack; a halted project starts no run. Removal proof: the shape check removed lets a bare option
  through. Depends on: L4a, wave 22's roles table and lessons door. Core: the kind of change `docs/research/*.md`
  admitted (that path only, the label first, approval always) 25; the landing-side shape check (every option has
  source and quote; the file's machine block parses) 30; about 55. Grows: `modelchoice` +6.
- **W23-L5. What the kit can verify, on request, never in the merge job.** `factory libs verify <research file>`
  checks, with its own bounded reads of the registries' public JSON (host list in the pack or settings, timeouts, byte
  limits, no secrets, no redirect off the list): that the package exists at that version, its declared licence, the
  date of its last release, and that the quoted line is on the page named. Result beside the file: `verified`, `not
  found` or `could not be reached`. It runs on the owner's or a maintainer's machine when asked. A repository younger
  than `citation_min_repo_age_days` (starting at 90, from main) is refused as a source. Test (`tests/test_w23_l5.py`):
  a stub registry on a local port for each ecosystem: found, missing, wrong version; a page without the quote; a host
  not on the list refused; a timeout says "could not be reached"; a young repository refused. Removal proof: the host
  list removed reaches a host off it. Depends on: L4b. Core, in `sfk/citations.py`: `source_too_young` 15. Grows:
  nothing. Real run only: the registries' real answers and rate limits.
- **W23-R3. Two sources, in this order, each cited so the kit can verify it.** First the project (the code index and
  the library picture say what it already does; a design that re-implements what an approved library or module does is
  refused by the stage's own check unless it says why); then the outside, only when the project does not settle it
  (and first when no code exists: "no code to read"). A paper is cited by its arXiv id or DOI plus one quoted line the
  kit finds on the page; a project by its registry or repository page plus a quoted line of its own description. The
  verifier (L5 extended: arXiv and DOI resolvers, repository pages, an allowlist, public pages only) reads and fetches
  in `research`; THE STRIKE IS THE CORE'S: a citation the verifier cannot confirm is struck before the owner sees it
  and the owner is told how many were struck. Test (`tests/test_w23_r3.py`) with a stub of each host: a real id with
  its line kept; an id that resolves to another title, a line not on the page, a host off the list: each struck, and
  the count shown. Removal proof: the strike removed shows an unverifiable citation. Depends on: L5. Core, in
  `sfk/citations.py`: `strike_citations` (which citations stay, which are struck, the count) 30. Grows: nothing.
- **W23-R4. The output: few options, the simplest as the labelled recommendation.** Two to four options (one is
  allowed when the project already settles the need). Per option: the cost at the stated scale as an EXPRESSION over
  the constraints block's symbols (a small safe evaluator: numbers, the four operations, powers, named symbols,
  nothing else; a figure the kit cannot recompute is refused), what it needs, what breaks first and at what size, how
  hard it is to run and to change. The kit computes SIMPLICITY as the tuple (new packages, new services, new modules
  or areas) and the simplest that meets the numbers is the RECOMMENDATION, labelled as one, with the tuple beside it;
  a recommendation that is not the simplest carries "the simple option fails here because ..." and an evidence item;
  two options whose requirements and expressions are equal are refused as one. The owner chooses. Test
  (`tests/test_w23_r4.py`) with a stand-in, through the real merge job's landing of the decision change: a
  recommendation of the complex option with no stated failure is flagged with the tuple; a cost with no derivation is
  refused at landing; of two options that meet the numbers the simpler is the recommendation. Removal proof: the
  evaluator removed accepts a figure with no derivation. Depends on: R2, R3. Core, in `sfk/optionrules.py` (ruled
  core: the landing refuses on it): the safe evaluator 70; the tuple and the recommendation's check 30; the refusals
  (no derivation, equal options, a non-simplest recommendation without its reason) 30; about 130. Grows: nothing.
- **W23-R5. Steelman, by the other family.** Before the owner sees the answer, the other model family gets the answer
  and the verified sources and writes, for each rejected option, the strongest case for it, and for the recommendation
  the strongest case against, in the same format, citing only verified sources; it may not add a recommendation. The
  owner sees the answer, the strongest counter-case per option, and what survives (a counter-case whose source was
  struck is shown struck). ONE pass, shown: the counter-case is a finding of the review step the kit already has and
  rides its rounds, never a loop of its own. The test goes through the real prompt builder (`agents.prompt`) and
  proves no analysis paragraph reaches the steelman's prompt. Test (`tests/test_w23_r5.py`) with stand-ins: a
  counter-case citing a struck source is marked; the second family cannot add an option; the counter-case is shown and
  no extra round is made; a halted project starts no steelman. Removal proof: the finding path removed hides the
  counter-case. Depends on: R4, L4b. Core: the run-start check (rule 9) 8; the steelman's finding as a kind of finding
  of the review step 25; about 33. Grows: `modelchoice` +6.
- **W23-R9r. The spec's bar, the reviewer's seven questions.** The spec's review gains a step in which the reviewing
  family reads the spec as the hardest expert reader would (a rubric, never a named person) and answers each of seven
  questions in ONE sentence with a pointer into the spec or "missing": (a) the simplest thing that could work and why
  this is not it; (b) the baseline and the number by which this beats it; (c) whether it meets the constraints at the
  stated scale, by arithmetic or measurement; (d) what to delete and lose nothing; (e) what is new and whether it is
  needed; (f) what breaks first and how we would know; (g) what the spec does not know. An answer whose pointer is not
  in the spec is "missing". The findings are findings of the existing review step: they ride its bounded rounds, then
  a person; on a small task they are shown and hold nothing. The page shows all seven in plain words and names the
  deterministic refusals. Test (`tests/test_w23_r9r.py`) with stand-ins: a "missing" on a risky spec is a finding that
  rides the rounds; on a small spec it is shown and does not hold; an answer with no pointer is "missing"; a halted
  project starts none; the published-words test scans for any real person's name in the rubric, prompt or page.
  Removal proof: the pointer check removed accepts a restatement. Depends on: R9d, R5. Core: `pointer_found` (the
  answer's pointer exists in the spec, else "missing") 25; the findings into the rounds (small tasks hold nothing) 30;
  the run-start check 8; about 63. Grows: nothing.
- **W23-L6. The choice becomes a convention.** On the owner's approval of a research change on the page, the kit opens
  a SECOND change in the project's pack: `conventions/libraries-<job>.md` with a machine block (`use`, `retire`,
  `for`, `decided`, the research id) and NOTHING the research wrote: its text is made from the block in fixed kit
  sentences, any prose is the owner's own typing. "Retire" means do not add, do not extend; it is not a rewrite order.
  A block naming a package no manifest declares is accepted but flagged. Test (`tests/test_w23_l6.py`): an approved
  research change opens the convention with the block; an unapproved one opens nothing; an instruction planted in a
  fetched page appears in no prompt and no convention. Removal proof: the approval check removed opens the convention
  without the owner. Depends on: L4b, L8's block reader. Core: `open_convention` (press to second change; bound to
  this research id and version) 30. Grows: nothing.
- **W23-L3b. The library review.** `factory libs review`, asked for by the owner and OFFERED ONCE, on the page and by
  `factory libs show`, on a project that declares more than a threshold of packages (set-up and adoption are not
  touched: `onboarding` has no room) (the cost said first as the runs and hours the tool reports), asks the researcher
  to read the library picture and PROPOSE overlap groups. Each proposal is a question on the page, never a fact in the
  map: the group, each member's one-line description quoted from its registry page, its version and the areas that use
  it (copied from L2). A proposal whose quoted description is not on its page is REFUSED before the owner sees it (the
  core's decision, as R3's strike). The owner approves a group (the kit opens a pack change adding
  `libraries/<group>.json`) or dismisses it (remembered, never asked again; a new member makes a new proposal). THE
  KIT NEVER STATES AN OVERLAP THAT IS NOT IN AN APPROVED GROUP. Test (`tests/test_w23_l3b.py`) with a stand-in tool
  and a stub registry: a proposal whose quote is not on the page is refused before it reaches the owner; an approved
  one opens the pack change and L3 then states the overlap; an unapproved one is stated by nothing; a dismissed group
  is not offered again; the offer is made once, on the page and not in set-up; a halted project starts no review.
  Removal proof: the quote check removed shows an unchecked proposal. Depends on: L3, L4b, L5. Core: the
  press-to-pack-change 25; in `sfk/citations.py` `proposal_quote_refused` 20; about 45. Grows: nothing (the one offer
  is a record in `libraries`; if the owner wants it in set-up, `onboarding` needs an owner's line of about 6).
- **W23-R6 (slice two). The spike, measured and not only cited.** A spike card (a kind of card with a time box and a
  size box, in the sandbox, its code never landed) in which an agent writes a small script that generates data of the
  STATED shape (synthetic, from the constraints block; never production data) and runs the options at two or three
  sizes, recording wall time, the children's peak memory (`resource` with RUSAGE_CHILDREN) and the growth between
  sizes, at least three times with the spread shown (a winner inside the noise is refused); the data's distribution
  (skew, key cardinality, null rate) is a field of the constraints block; the METHOD is approved before the run, by
  the checker role. Shown as "measured here, on this machine, with this data, on this date". Until it is built the
  owner can open a plain task for a measurement. Test (`tests/test_w23_r6.py`) with a stand-in: a spike with numbers
  at two sizes is accepted; one with no growth is refused as not showing scale; production data in the script is
  refused by the scan; a halted project starts none. Removal proof: the never-lands rule removed lands a spike.
  Depends on: slice one run on a real project. Core: the spike card kind (box enforced, never lands, sandbox only
  through the probed wrapper) 45. Grows: nothing.

### Lane E1: providers as a pack part (packages `providers` and `infra`; needs wave 22's infrastructure tasks I1 to I6 on the branch: the probe, the lint, the plan reader, the apply, the drift and the steps are there at this head; one builder)

- **W23-P1a. The provider part: format, reader, check, proof.** A seventh pack part, `providers/<name>.json`: data
  only, the pack's limits, read from main only, approved by the owner like a profile and proved at the landing step
  like one. It holds `tool`, the command templates `plan_cmd`, `apply_cmd`, `read_cmd`, `drift_cmd`, `cost_cmd` over a
  CLOSED set of placeholders the kit fills (an environment, a plan file, a resource id: no model text can reach a
  command), `reader` (paths into the tool's JSON onto the kit's change list `[{kind, name, action, per_hour, store,
  widens}]`; unknown stays unknown), `credentials` (secret NAMES for plan and for apply; `scope: single` for one key),
  `destroy` (which actions count as removing), `refused` (the data-store types, and for each the risky attributes
  whose UPDATE needs the second yes; the types that widen access), `lint` (what a change to its files may not
  contain). The kit ships `aws` and `cloudflare` parts; a third costs a file. The fifth landing's ruling is part of
  the format: an UPDATE of a listed data-store type that touches a risky attribute needs the second yes and the page
  names the attributes; an unknown type that is updated needs the owner's attention. Test (`tests/test_w23_p1a.py`)
  through `factory pack check` and the merge job's landing step: a third provider added as a file only works with no
  change to the kit; a part whose reader reads its own recorded output wrong does not land (its fixtures hold a
  recorded plan that makes one thing and removes one, and a recorded read-back); a field the reader does not know
  stays "unknown", never fine; a part with no risky-attribute list for a data-store type is refused. Removal proof:
  the landing proof removed lets the wrongly reading part land. Depends on: wave 22's I1 to I6. Core, in
  `sfk/pack.py`: `providers_check` (limits, closed placeholders, fields known, lint shape, refused types and
  attributes) 45 and `providers_prove` (the recorded plan and read-back read right) 40; about 85. Grows: `providers`
  (new, about 410); `teampack` +4.
- **W23-P1c. Wave 22's infrastructure block, read through the part.** Wave 22's I1 (settings default from the part;
  `infra_providers` lists the ones in use), I2 (the lint list comes from the part), I3 (the plan reader reads through
  the part), I4 (the refused list moves into each part), I6 (the service kind `infra` names a provider), I8 and I9
  (drift and spend call the part). THE SECOND YES DECIDES AN APPLY, so its rule is core: it reads the part's
  `refused`, `destroy` and the update rule above (a data store removed or replaced; an update of a listed type
  touching a risky attribute, the attributes named on the page; access widened; an unknown type removed, replaced or
  updated) and demands a separate yes. Everything else in the infrastructure block is unchanged: approval bound to the
  plan's hash, apply only on the checks machine, scrubbing, a halt stops plan and apply, the repair card, the drift
  card once per run, the spend limit, no agent holds a key. Test (`tests/test_w23_p1c.py`) through the real plan, the
  page and the apply: the `aws` part's plan with a data store updated on a risky attribute needs the second yes and
  the page names the attribute; an unknown type updated needs the owner's attention; a lint refusal comes from the
  part's list; the same tests with a third part given only as a file. Removal proof: the second yes read from the part
  removed applies an update without it. Depends on: P1a. Core, in `sfk/providerrules.py`: the part's lint list loaded
  where the lint refuses 15; `second_yes` (remove, replace, risky update, widening, unknown type; the attributes
  named) 40; the service kind naming a provider for the apply's secrets 12; the drift and cost calls 10; settings
  (`infra_providers`) 6; about 83. Grows: `infra` +30.
- **W23-P1b. The shipped example part for a rental marketplace.** `gpu-rental-example`, `one_key: true`, `kind:
  rented-compute`, with the five templates over the marketplace's command-line tool. FIRST STEP: read the provider's
  public documentation and write down, for each command the part holds, the page it came from; a command with no page
  is not put in the part (the design's authors could not reach those pages; nothing about their commands, key
  handling, labels or billing is taken as known). The part is proved at the landing step with recorded output the
  builder takes from the tool's own documentation or a real run, never invented, and is marked "not run against a real
  account" in `pack check` and on the page until a real run. For a `one_key` part the kit runs NONE of its commands
  anywhere but the checks machine, and `factory doctor` says so in words. Test (`tests/test_w23_p1b.py`) with the
  rental stand-in (a command in `tests/fast.py`'s style that keeps its machines in a file: list, create, destroy,
  usage): the part's templates run against the stand-in; the one-key rule refuses them off the checks machine; the
  page says "not run against a real account". Removal proof: the one-key check removed runs a command on the owner's
  computer. Depends on: P1a. Core: `where_may_run` (a part that is one-key runs only on the checks machine; called
  before every command of any part), in `sfk/providerrules.py`, 25. Grows: nothing.

### Lane E2: rented compute (package `compute`; new core module `sfk/computerules.py`; after E1; one builder)

Guards, separately named so that each failure has its cover: ceilings and the read-back cover a plan that is wrong;
labels and the unplanned report cover a machine nobody planned; the kill switch covers the owner's own decision to
stop; the cap policy covers a day's cost that is rising. The design promises that each leftover is said, not that
money cannot be spent. The old P5 is split in two so that no task depends on one that depends on it: P5a (the
read-back) is built first; P4's ceilings count from it; P5b (the apply and the labels) follows P3 and P4.

- **W23-P2. `infra/compute.json`.** The desired state `[{name, provider, kind, gpu, count, max_price_per_hour, image,
  env names (never values), lifetime_hours}]` an agent may write in a pull request like any infra card. The merge
  job's grade checks the file: no free text reaches a command, environment NAMES only, the provider must be one the
  project has a part for ("this project has no provider part for X: adding one is a pack change you approve"). The kit
  reads back what is alive with the part's `read_cmd` and computes the difference itself. Test
  (`tests/test_w23_p2.py`) through the grade of a pull request that edits the file: a field holding free text, a value
  in place of a name, or an unknown provider is refused with the line; a good file gives exactly the creates, scales
  and destroys that differ from the stand-in's list. Removal proof: the free-text check removed lets a planted shell
  fragment reach the command template. Depends on: P1a. Core: `compute_file_problems` (types, names against values,
  known provider, the line) 45. Grows: nothing.
- **W23-P3. The compute plan, and the approval bound to its hash.** The plan in words: what it would make, scale and
  destroy, the cost per hour of each and of the whole, the cost of 24 hours (figures from the part's `cost_cmd`, said
  as the provider's, not as a bill). The owner approves that exact plan (a record for `compute/<card>/<plan hash>`; a
  changed desired state voids it); a page with no buttons shows the one command to copy. Test (`tests/test_w23_p3.py`)
  through the machine's pass and the page: press, change the desired state, next pass: the press is not used and the
  page says why. Removal proof: the hash left out of the item's name applies a changed plan. Depends on: P2. Core:
  `compute_plan_item` (the item's name carries the hash; a press for another hash is not used) 25. Grows: nothing.
- **W23-P5a. The read-back, and what a mismatch does.** What the provider says is alive is read with the part's
  `read_cmd` and mapped to the change list; after every apply it must equal what the plan said, and a difference is a
  page item at the top and a repair card by the existing rule. For a `one_key` part the plan's read-back also runs
  only on the checks machine. Test (`tests/test_w23_p5a.py`): a one-key plan's read-back asked for on the owner's
  computer is refused in plain words and doctor says why; on the checks machine it runs and lists what the stand-in
  holds; a stand-in that made one machine fewer than planned gives the page item and the card; the read-back removed
  leaves it unreported. Removal proof: the mismatch check removed leaves the missing machine unreported. Depends on:
  P1a, P1b. Core: `readback_mismatch` (to the page item and the repair card) 30. Grows: `management` +2 (a hook),
  `compute` +10 (the item's words).
- **W23-P4. The ceilings.** `compute_max_machines`, `compute_max_per_hour`, `compute_max_per_day` (read from main,
  changed only by the owner). The apply refuses any plan whose result, counted from what is ALIVE (P5a's read-back)
  plus what the plan adds, would pass them, whatever the owner approved; if the day's spend cannot be read, creates
  are refused (fail closed). Test (`tests/test_w23_p4.py`) with the rental stand-in holding two machines and
  `compute_max_machines` at 2: an approved plan that adds one is refused with the numbers in words; a plan that passes
  the per-hour or per-day ceiling is refused; unreadable usage refuses a create. Removal proof: count from the plan
  only and the two-machine test fails. Depends on: P5a. Core: `ceiling_problems` 45; settings rows 8; about 53. Grows:
  nothing.
- **W23-P5b. The apply on the checks machine only, and the labels.** The apply runs only on the checks machine, only
  the saved plan whose hash was approved, with the provider's key that exists only there, and only after the ceilings
  (P4) pass; each machine the kit makes carries the project and the plan hash. Test (`tests/test_w23_p5b.py`): the
  plan on the checks machine runs and the stand-in's machines carry the project and the hash; asked on the owner's
  computer it is refused in plain words; a plan with a changed hash is not applied; a plan over a ceiling is not
  applied. Removal proof: the machine check removed lets the owner's computer run it; the hash check removed applies a
  changed plan. Depends on: P3, P4, P1b. Core: `apply_gate` (machine, hash, one-key, ceilings first) 40. Grows:
  nothing.
- **W23-P6. Unplanned machines.** A machine alive that no approved plan names is reported FIRST on the page with its
  cost per hour and "made by someone else or by an old plan"; the kit NEVER destroys it by itself; one press (an
  owner's record for that machine's id) destroys that one. Test (`tests/test_w23_p6.py`): the stand-in holds an
  unlabelled machine; three passes report it and destroy nothing; the press destroys that one and no other. Removal
  proof: a pass that destroys what it did not label fails the test. Depends on: P5b (the labels). Core: `destroy_gate`
  (an owner's record for this id, or the cap policy's own rule for labelled ones) 30. Grows: nothing.
- **W23-P7. The kill switch.** A file the owner drops on the checks machine (`.factory/state/compute-stop`) and the
  same as an owner's record the page offers ("stop all new compute") block every create and every scale at once; a
  pass reads it first, so nothing is made between passes; destroying stays allowed. Test (`tests/test_w23_p7.py`):
  with the file an approved create is not made and the page says why; with the record the same; with neither it is
  made; a destroy runs under both. Removal proof: the read removed makes the create. Depends on: P5b. Core:
  `compute_stopped` (the file and the record) and its place first in the pass 30. Grows: `management` +8 (a control
  record of the same kind).
- **W23-P8. The cap policy, and the over-lifetime item.** `compute_on_cap`: `alert` is the default (the page says so
  at the top and further creates are refused); `destroy-to-cap` exists only if the owner wrote it (the newest LABELLED
  machines are destroyed until the day's cost is under the cap), and the page says in plain words what it will destroy
  BEFORE it is switched on, and says it only when the setting is on (rule 14); it is the only destroy the kit ever
  does on its own. A machine past its planned lifetime is a page item with its cost and one press to destroy; it is
  not destroyed by the kit. Test (`tests/test_w23_p8.py`): the cost passes the cap with the default: the page says so,
  nothing is destroyed, the next create is refused; with `destroy-to-cap` the newest labelled machines go until under
  the cap and no unlabelled one is touched; a machine past its lifetime is an item and is not destroyed. Removal
  proof: the default changed to destroy fails the first case. Depends on: P5b (the labels), P4. Core: `cap_action`
  (which machines, newest labelled first, never unlabelled) 45. Grows: nothing.
- **W23-P9. `factory compute status` and the roster lines.** Read-only: what is alive, the cost per hour, what was
  spent today. For a `one_key` part asked on the owner's computer it shows what the checks machine last read and when
  ("as read by the checks machine at <time>") and starts no provider command there. Test (`tests/test_w23_p9.py`)
  through the real command and the page: the list with costs; the one-key case starts no provider command; the roster
  rebuilt from the provider with the local records removed lists the same. Removal proof: the one-key guard removed
  runs the command on the owner's computer. Depends on: P5a. Core: the one-key guard's call 8. Grows: `management` +4
  (a hook), `compute` +20 (the roster lines' words).

What still gets through, said in the page's words: usage read late (the day's cost can lag the real bill); a kill
switch that acts at the next pass (a machine already alive keeps costing until someone destroys it); a provider that
bills by the minute before the read-back (a machine made and gone before the next read is paid for and never seen); a
one-key provider's key, which can make and destroy, held on the checks machine. What the kit will not do: schedule or
autoscale machines, pick a provider or a price, re-create a machine a marketplace took back (it says "gone" and waits
for a new plan), manage a model's weights or data, destroy a machine it did not label.

### Lane E3: security scanners as gates (package `scanners`; new core module `sfk/scanrules.py`; after E1; one builder)

- **W23-P10. The scanner profile.** A scanner (dependency, code or container) is a gate profile of the kind a test
  runner has, with one addition: `block_at` (a severity). The profile says how to start it and how its report reads:
  `found`, `clean` or `did not run` (no token, no network, a timeout, a crash, an unreadable report: never clean, and
  the landing waits on it as on a test that did not run). A finding at or above `block_at` that is not in the baseline
  blocks the landing; below it is shown and blocks nothing. The profile is proved at the landing step with two
  recorded outputs (one with findings, one clean). Test (`tests/test_w23_p10.py`) through the merge job's grade with a
  scanner stand-in that prints a recorded report: the three states; no token, a timeout, a crash, an unreadable report
  each hold the landing. Removal proof: reading "did not run" as clean lets the landing through. Depends on: P1a (the
  pack-check shape the profile's check and proof reuse, counted there). Core: `scan_state` (report to found, clean,
  did not run, through the existing not-run state) 30; `blocks_landing` (severity against `block_at`, baseline
  subtracted) 25; about 55. Grows: nothing.
- **W23-P11. The baseline.** `.factory/baselines/<scanner>.json` holds a fingerprint of each finding that exists today
  (the rule id, the file, a hash of the matched text), so day one is not a wall. It is created and changed only by a
  change of its own that the owner approves; the merge job refuses a pull request that edits it from a builder; the
  page shows its size and the worst finding in words, never the list. A fixed finding leaves it by a kit-opened change
  that only DELETES: it needs no owner's record PROVIDED the merge job checks that it is a pure deletion (every line
  removed, none added or edited); any addition is the owner's change (ruled). Test (`tests/test_w23_p11.py`): a change
  that edits the baseline file is refused by the merge job; a finding in the baseline does not block and a new one
  does; a kit-opened deletion of a fixed finding lands without the owner's record; a change that deletes one line and
  adds or edits another is refused; the next scan cannot put a fixed finding back without the owner. Removal proof:
  the refusal of a builder's edit removed lets a builder baseline a finding; the pure-deletion check removed lets an
  addition through as a deletion. Depends on: P10. Core: the baseline path in the merge job's refused-for-builders
  class 25; `fingerprint_in_baseline` 45; `baseline_pure_deletion` 40; about 110. Grows: nothing.
- **W23-P12. The scan phase.** The scan is a phase of its own inside the probed wrapper, apart from the test phase:
  the scanner's token (from `secret_cmd`) is in that phase's environment only; the network is open to the scanner's
  named host and no other, which the kit CHECKS where the probe can read the wrapper's network rule and REFUSES to
  start the phase if the rule is wider; where the probe cannot read it the page says "the wrapper you give must allow
  only <host>; the kit could not check it" and says nothing stronger (rule 14). No agent run ever sees the token.
  Where the scanner is down the landing waits with "the scan did not run: <why>"; the owner's only way past is a
  record for that exact version ("land this one without the scan"), never a setting that turns scanning off. Test
  (`tests/test_w23_p12.py`): the stand-in records its environment and network: the token is present only in the scan
  phase, absent from the test phase and every agent run; a host other than the scanner's is refused; a wrapper whose
  probed network rule is wider than the one host does not start the phase; a wrapper whose rule the probe cannot read
  gives the "could not check" sentence; the exception record for one version lets that version land and not the next.
  Removal proof: the token in the test phase's environment fails the canary check; the network-rule check removed
  starts the phase under a wide rule. Depends on: P10. Core: `scan_phase` (the one environment, the one host,
  did-not-run holds) 45; `network_rule_refused` (the probe's reading of the wrapper's rule, a wider one refused) 25;
  `scan_exception` (a record for this exact version) 25; settings (scanner host, token name) 6; about 101. Grows:
  nothing.
- **W23-P13. The container scanner on promotion.** A container scanner needs the built image: it is a gate on the
  promotion of staging to production, not on the landing. Test (`tests/test_w23_p13.py`) through the release path: a
  finding at or above `block_at` in the staged image stops the promotion and not the landing; a scan that did not run
  stops it too. Removal proof: the gate moved to the landing fails the test. Depends on: P10. Core:
  `promotion_scan_gate` 30. Grows: nothing.
- **W23-P14. Findings in plain words, scrubbed and fenced.** "Your change adds a library with a known attack (one
  serious problem; the fix is version 2.3 of `<library>`)." The scanner's own text is scrubbed and put through the
  core's one fence, never pasted as the machine's own words. Test (`tests/test_w23_p14.py`): a report whose text
  carries factory marks or a secret is shown in the kit's words, scrubbed, never as the machine's own mark (the
  forged-text checks of `test_attacks_sf8` run on a report). Removal proof: the fence removed lets the planted mark
  through. Depends on: P10. Core: the call to the fence 8. Grows: nothing.

### Lane E4: the joins and the demo step (after E2, E3 and wave 22's managing layer; one builder)

- **W23-P15. The joins.** The inbox kind "infrastructure request" (a request said in any chat is an item; the owner
  confirms; it becomes an infra card that edits `infra/compute.json`; nothing is made by being said; a scanner finding
  is not an inbox item); the roster lists live compute first when it is unplanned and each scanner gate's last state;
  the kill switch is a control record; the hand-over lists live compute, unplanned machines, open baselines and scans
  that did not run; the digest gains one clause ("compute: 2 machines, 0.80 an hour, 6.40 today of 20", the figures as
  the provider reports them); the page puts over-ceiling, unplanned machines and a scan that did not run first, each
  with what to do. Test (`tests/test_w23_p15.py`) through the pass and the page: the request becomes an item, is
  confirmed, becomes a card and creates nothing; the roster lists the unplanned machine first; the digest carries the
  clause. Removal proof: the join removed leaves the item out of the roster. Depends on: P6, P7, P9, P11, wave 22's
  inbox and management. Core: the new inbox kind's admission (what a proposal of that kind may ask for) 15; the
  control record's admission 15; about 30. Grows: `inbox` +25; `management` +20 (hand-over hooks), `compute` +30 (the
  digest clause and the roster's words).
- **W23-P16. The demo step.** One step through the walk with the rental stand-in and the scanner stand-in: a plan, an
  approval, a create, a read-back, an unplanned machine reported, the kill switch dropped, a scan that did not run
  holding a landing. Test (`tests/test_w23_p16.py`): "every step is done" on the merged tree. Removal proof: any guard
  removed fails its step. Depends on: P15. Core: none.

### Lane G: the page's pause and halt (after wave 22's controls; one builder; added from builder 10)

- **W23-H1. A page button to START a pause or a halt.** Today only the commands start a pause or a halt; the page only
  ends them. A press by the owner on the page writes the same record the command writes: a control only ADDS a hold
  (wave 22's rule); it releases nothing, and a pause or a halt it starts stops new model runs at once (rule 9) and
  says so in plain words. A press from inside an agent's run is refused as every owner-only command is. Test
  (`tests/test_w23_h1.py`) through the page: a press starts a pause; a press starts a halt; the next pass starts no
  run; a press by anyone but the owner, or from an agent's run, is refused; the page's existing ending of a hold is
  unchanged. Removal proof: the owner-only refusal removed lets an agent's press start a halt. Depends on: wave 22's
  controls (M3). Core: `press_hold` (owner only; pause or halt; adds a hold record; refused inside an agent run) 30.
  Grows: `management` +20 (the page's words and the roster line).

### Lane F: deep reading (package `deepread`; new core module `sfk/calledges.py`; one builder for the core hooks, others for the readers; the spikes first)

Staged, never all at once: the hand rules are always the floor; each tier above is optional, out of process,
time-boxed, tied to a commit, and built only for a language its spike approves. Every edge carries `{from, to or
candidates, kind (call, reference, inherit), certainty (exact, by-name, may), source}`; `exact` comes only from a
compiler-based index at the commit it names; a `may` edge only ADDS tests, so the affected-tests rule can only become
safer than today.

- **W23-C9. The spikes that decide, run first, as plain tasks the owner opens (Ruling 2).** S1: the reference syntax
  reader's time and memory per file on three public projects, per language, against the budget (10 ms per file, 2 GB);
  S2: per language, call sites found by the reader against the hand rules and a plain search, by hand on ten functions
  per language; S3: on a public Scala project and a public Java one, the share of call sites by name that resolve to
  two or more candidates, which decides whether C4 and C5 are worth building. Numbers recorded as "measured here". C3
  is not built for a language whose S1 or S2 fails; C4 and C5 are not built if S3 is small. Test
  (`tests/test_w23_c9.py`): the recorded table is on the branch, names the three spikes, and marks every figure
  "measured here". Removal proof: a figure without the mark fails the test. Depends on: nothing. Core: none.
- **W23-C2. Python calls by name, no dependency.** The standard library's parser records call sites by name with
  lines, in `deepread` (not `readers`): a call that matches one definition in scope is `by-name`, two or more `may`.
  Test (`tests/test_w23_c2.py`) against the public project already used for Python: the share of call sites by
  certainty, and the callers of ten chosen functions against a plain search, by hand. Removal proof: the reader
  removed gives no edges. Depends on: nothing. Core: none.
- **W23-C1. The edge model and its use.** The edge record, stored in `deepread` beside the file records (tied to the
  commit by content hash, as the analysis paragraphs are: the map's own records are unchanged, since `codemap` has 2
  lines of room); `map callers <symbol>` and `map callees` as `deepread`'s own command; the affected-tests rule adds
  the tests that call a changed function, directly or through up to N hops, to those the import edges give; a stale
  edge is marked. Test (`tests/test_w23_c1.py`) on a generated project with known calls (a direct call, a call through
  an alias, two definitions of one name: a `may` pair): the right edges and certainty; the affected tests include the
  caller's test and never lose one the import edges gave; the same commit gives the same bytes. Removal proof: the
  call-edge rule removed drops the caller's test. Depends on: C2. Core, `sfk/calledges.py`: `affected_by_calls` (which
  tests the call edges add, to N hops) 45; `never_less_safe` (the union only grows) 15; about 60. Grows: nothing.
- **W23-C6. Honest use in `map reach` and the affected tests.** `map reach` states the source of every edge it counts
  ("1,007 importing files; 312 call sites: 240 by name, 58 may, 14 exact"); a project with no edges from a tier says
  so, not zero. Test (`tests/test_w23_c6.py`) through the real command on the generated project: the sentence with the
  counts; no edge of a tier that was not read. Removal proof: the source removed from the sentence fails the test.
  Depends on: C1, C2's reader. Core: none beyond C1. Grows: nothing (the sentence is in `deepread`'s command;
  `mapquery` has 26 lines of room and is not used).
- **W23-C8. Cost, and what the kit does when a tier is over budget.** Each tier runs under a time box and a memory
  limit (from the constraints: a cold build in minutes, at most 2 GB on a laptop) and says what it did: "syntax tier:
  18,200 of 27,754 files, stopped at the time box"; the hand rules are always the floor. A cold and an update build
  are measured on the public projects used before, with each tier on and off, in the same table as today's numbers.
  Test (`tests/test_w23_c8.py`) with a stub that is slow and one that is large: the time box and the limit hold and
  are said. Removal proof: the box removed lets the slow stub run on. Depends on: C2's reader. Core: `tier_box` (the
  limit and what it says on stop) 25. Grows: nothing.
- **W23-C3 (slice two, per language the spikes approve). The syntax reader pack, optional, out of process.** A pack
  part that names a reader command, its interpreter (its OWN, newer than the kit's floor, in a virtual environment the
  pack names and `doctor` checks; the core stays on 3.9), the languages it covers and the pinned versions and
  checksums of its grammars (not a bundle whose parsers are fetched at run time). The kit runs it in a subprocess on a
  changed-file batch and reads JSON lines back (definitions with lines, call sites by name, references by name,
  imports); it NEVER imports it; a missing interpreter, a crash, a timeout or a memory limit falls back to the hand
  rules for that file and says so in the map. Anything it downloads is fetched only at set-up, pinned and checksummed,
  shown to the owner first (rule 16); at run time a missing or mismatching parser is not fetched and not used. Covered
  first: the languages S1 and S2 approve; Vue (parses, gives no symbols) and Swift are listed as not covered with the
  reason. Test (`tests/test_w23_c3.py`) with a STUB reader command: the contract, the fallback on crash, on timeout,
  on a partial answer; a checksum mismatch at run time uses nothing and says so; no fetch is attempted at run time; a
  language the pack does not list is still read by the rules. Removal proof: ignore the fallback and a crashing stub
  breaks the build. Real run only: the reference pack on the three public projects. Depends on: C9 (S1, S2), C2. Core:
  `readerpack_check` (interpreter named, versions and checksums stated, in `sfk/pack.py`) 40; `reader_checksum` (use
  or refuse at run time) 30; about 70. Grows: `teampack` +4.
- **W23-C4 (slice two, only if S3 shows the need). The meaning tier: import an index the project's toolchain made.**
  `factory index import <file>` reads a code-index file (a Protobuf stream, read by a small hand decoder in the
  standard library from the published schema, with a size limit and a streaming read) and stores `exact` edges and
  definitions at the commit the index names; an index of another commit or an unknown tool version is refused with the
  reason; a truncated file is refused, not half read. `factory index run <language>` runs the indexer the pack names
  ONLY inside the probed wrapper (it builds the project, which the map never does), never in `map build`; in practice
  mode it is refused with the reason. An `exact` edge may narrow the affected-tests rule only where a project opts in.
  Test (`tests/test_w23_c4.py`): a hand-made index with known occurrences gives the right edges; a wrong commit is
  refused; a truncated file is refused; the run refused outside the wrapper. Removal proof: the sandbox-only gate
  removed runs the indexer in `map build`. Depends on: C1, C9 (S3). Core: `index_gate` (sandbox only) 35;
  `import_validity` (commit, tool version, size, truncation) 15; `exact_narrowing_optin` 30; about 80. Grows: nothing.
- **W23-C5 (slice two, only if S3 shows the need). Scala's gaps.** Where the project's build produces SemanticDB, the
  importer reads its files (also Protobuf) and records occurrences the compiler resolved: calls by type, inherited
  members and implicit conversions as the compiler recorded them. Whether macro-expanded code and synthetic implicit
  arguments are recorded is UNVERIFIED; the design claims only what the measured run on the public Scala project
  shows, and the named gaps stay in the interface document until a measurement closes each. Test
  (`tests/test_w23_c5.py`) as C4. Real run only: callers of a central function against the plain search and the
  by-name edges. Depends on: C4. Core: none beyond C4.
- **W23-C7 (slice two). Jobs in the map.** A job `{id, framework or "plain", entry, what starts it, reads, writes}`
  with the line and HOW IT WAS FOUND for each read and write, in order of strength: a literal in the call (a framework
  pack rule, L7); a constant an exact index resolves; lineage metadata the project already emits (WHICH FORMATS ARE
  USED BY WHICH FRAMEWORKS IS UNVERIFIED and is the first step of this task, before any code, each claim verified or
  marked); a labelled description by the analysis role, shown as "may read something the reader cannot name here
  (line)", never as a fact. What starts a job is read from files the kit already reads by rules in a pack. Shown in
  `map show <area>`, in the agent's slice and the brief as measured text. Test (`tests/test_w23_c7.py`) on generated
  jobs (literal paths, a constant, a built name): the right reads and writes, the right "how found", the built name
  listed as "cannot name here". Removal proof: each rule removed loses its line. Depends on: L7, C4 (for the constant
  case). Core: none. Grows: `prompting` +15.
- **W23-C10. The real run.** A recorded run on the public projects and one private project, with the table of tiers,
  times, memory, the share of edges by certainty, and the by-hand checks of C2, C3, C5 and C7; the design is not
  called good before it. Whatever figures come from a private project stay out of this file and out of the
  repository's pages. Test (`tests/test_w23_c10.py`): the recorded table is on the branch and every figure carries its
  source (public project or "measured here"). Depends on: C1 to C8. Core: none.
- **W23-L9b. The real run for the libraries and the research.** Two real projects (one Python or JavaScript, one Scala
  with Spark, 100k lines or more, subscriptions only): the share of imports mapped to a declared package per ecosystem
  (the alias table's gaps), how many of 30 hand-checked reads and writes lines are right and how many are missed as
  "cannot name", how often a research answer's quote is on its page, whether builders with the "Libraries" section
  reuse the settled library more often than without it (the same spec planned twice), what a retire convention costs
  in refused changes that were fine, the share of citations that survive verification, whether the steelman changes
  the owner's choice, how often the owner chooses other than the labelled recommendation, how many tasks the weights
  mark `full` and how many runs and hours the stage took as the tool reports, whether specs written after a decision
  follow it more often than without. The design is not called good before it. Test (`tests/test_w23_l9b.py`): the
  recorded table is on the branch and every figure is marked with its source. Depends on: lanes A to D. Core: none.

## Not built in this wave, and said so

- Choosing a library, a provider or a price without the owner; any decision from a model's text.
- Upgrading or pinning dependencies; reading a vulnerability database; licence law (the licence is shown as declared,
  not judged); running a build or a package manager in `libs`; overlap by name or description or a model's word (only
  an approved group counts as measured).
- Executing or planning a data job, lineage by running it, a catalogue of every framework (two examples, and the pack
  part for the team's own).
- Emitting a decision's rule in the form a project's own linter reads (R7b); searching the web from the kit itself
  (the model tools read pages; the kit's own reads are a fixed, public, allowlisted set, on request).
- Anything about what a model tool costs or what a subscription's price is (only the runs and hours the tool reports).
- A compiler or type checker of our own; Swift's meaning tier (no indexer found) and Vue's symbols (no symbol query):
  both listed as not covered; macros, implicits and inherited members for any language until a measurement on a real
  project shows what a tool records; any tier that cannot be tied to a commit; any dependency in the core.
- Kubernetes operators, cost optimisation (cheaper machine, spot bidding), compliance reports, autoscaling, managing a
  model's weights or data, choosing a provider; scheduling machines on its own; re-creating a machine a marketplace
  took back; destroying a machine the kit did not label.
- The spike card (R6) and the deep-reading tiers C3 to C5 and C7 are slice two.

## Proof

- The coordinator's proof for the wave is added when the wave is frozen.
- What only a real account or a real run shows, said so on the page where it matters: the real marketplace tools'
  outputs and their price meaning (bid, on demand, interruptible); start-up latency and billing granularity; a machine
  that vanishes; a one-key provider's real limits; the usage read's accuracy and delay; real scanner reports (formats
  change with versions, so baseline fingerprints may churn) and their network needs; rate limits; whether the checks
  machine's hourly wake is quick enough for the owner's wishes (the kill switch holds from the next pass; creates
  happen only inside a pass); the registries', paper resolvers' and repository pages' real answers; how well a spike's
  timings predict the owner's machine.
