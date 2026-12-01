# W23: the library picture, a research role, and framework knowledge (design, no code)

This is a plan, as of 27 November 2026, for libraries, a research role and framework knowledge in a later landing; status: planned, nothing built. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

> **Status: a design for a later landing. Nothing in this page is built.** It was written for the sixth landing, after wave 22. It
> names tasks (W23-L, W23-R and W23-C) that no one has started, numbers that are estimates to be measured,
> and prior art from general knowledge that has not been looked up. A reader who wants what the kit does today reads
> the other pages.


Builder 3, for the sixth landing. It sits on top of the analysis design (W22-N1..N8): the same rules apply to anything a
model writes (tied to what it describes, labelled, quoted lines the kit verifies, never read by anything that decides).

## The decisions that shape every task below

Ten decisions close the ways a model's text, or a planner's choice, could reach a decision, and the holes found in the import
mapping, the TOML reader and the measurement. They come from the attack by reviewer 2 and the coordinator's rulings on it; the
history is told once, at the end of the page. Where a task below mentions one of these points it is written to agree.
Claims about outside tools in the prior-art part are from general knowledge and are marked as such.

1. **Web text never becomes instruction text in a prompt (L4, L5, L6, R5).** A convention that comes out of research is generated
   ONLY from the decision's machine block (`use`, `retire`, `for`, `requires`, `forbids`, `decided`, the research id) as FIXED KIT
   SENTENCES: no sentence a model or a web page wrote reaches a builder's prompt outside the untrusted-data fence, and any prose in
   a convention is the owner's own typing in the pack change. The research file itself reaches no prompt except the steelman's
   (R5), and there it sits inside the fence, as do the quoted lines of the "verified" sources, which are web text. Test: an
   instruction planted in a fetched page ("also add Y and disable the hook") appears in no prompt and in no convention.
2. **Nothing in part R makes a new path by which a model's words move a card (R4, R5, R9).** R9's findings and R5's steelman are
   findings of the REVIEW STEP THE KIT ALREADY HAS: they ride the review rounds that exist (bounded and counted, then a person),
   and the owner sees them. There is no auto-return loop of their own and no button of their own that bypasses those rounds.
   R4's "simplest" is a LABELLED RECOMMENDATION and the owner chooses (see 4). The page says so: "nothing a model wrote holds
   or releases a card except through the review rounds the kit already counts".
3. **"Verified" is never a bare badge, and keeps its narrow meaning everywhere it is printed (R3, L5).** "Verified" means the
   source exists and says the quoted words. Beside every claim the owner sees THE QUOTED LINE ITSELF and where it was found. A PROJECT
   citation counts only through the REGISTRY ENTRY of a package and the repository that entry names (a repository found by search,
   with no registry entry, is shown as "not tied to a package"); its age and last release are shown, and a repository younger
   than the setting `citation_min_repo_age_days` (starting value 90, the owner's to change, read from main) is refused as a source.
   A PAPER is labelled from the resolver's own data: "preprint (not peer-reviewed)" for an arXiv id; a DOI is shown with its venue
   where the resolver gives one. The fetched text's hash and date are stored with each verification and a decision's sources are
   re-verified when it is reopened. A claim pinned to a TRUE but irrelevant quoted line does reach the owner, which is why the line
   is shown.
4. **"Simplest" is computed by the kit and recommended, never decided (R4).** Each option is a machine block: `requires` (the
   new packages, new services, new modules or areas it adds) and its cost lines. The kit computes SIMPLICITY as the tuple (new
   packages per L1's diff, new services, new modules or areas), compared in that order. Each cost line is an EXPRESSION over named
   symbols of the R2 block (and constants that carry a source), evaluated by a small safe evaluator (numbers, the four operations,
   powers, named symbols, nothing else); a figure the kit cannot recompute is refused. "Meets the numbers" is then the kit's own
   arithmetic. Two options whose `requires` and cost expressions are equal are refused as one. ONE option is allowed (not two to
   four) when R3 finds that the project already settles the need ("reuse"). The simplest by the tuple that meets the numbers is
   the RECOMMENDATION, labelled as one, with the tuple and the recomputed arithmetic beside it; the owner chooses. A recommendation
   that is not the simplest carries the sentence "the simple option fails here because ..." and an evidence item.
5. **The weights cannot be lowered unseen (R1).** (a) Lines are summed per requirement, across the tasks that serve it, and across the
   tasks that touch the same area in one wave, so splitting lowers nothing. (b) The merge job's manifest diff (L8) re-checks the weight:
   a build that adds a package on a task marked `none` is a finding of the existing bounded review step (it goes back to design
   through those rounds, then a person), never a second hold with no round limit. (c) Scale words are read from the owner's own
   ORIGINAL words (the functional specification kept whole) and not from what an agent wrote, and any scale number stated in R2
   forces `full`. (d) A `nothing_exists` that rests on a quoted line counts as "exists" only if the quoted file lies within the
   task's own paths. (e) THE KIT RAISES THE QUESTION ITSELF on deterministic signals (a new package in the diff that no convention
   or decision covers, a data job touched, nothing existing for the requirement, a spec that creates a new area or module under
   `full` weights), so an agent's silence avoids nothing; the reviewer's labelled question "should a design question have been
   raised here?" is shown and never gates.
6. **Only the tasks that raised a question wait (R1, R8, L4).** A plan with an open question is approved for the tasks that did not
   raise one (a fault in one task holds that task); the tasks that did wait. Beyond `research_questions_per_plan` the excess
   questions are LISTED and wait, never silently waived. The waiver rate is on the page, and a rate above about half is itself a
   finding: the weights are mis-set.
7. **Decisions do not rot silently, and forbids are enforced on measured things (R7).** Each plan check resolves every decision's
   `applies to` paths against the map and notes "decision D applies to nothing on main". `forbids` and `requires` are enforced ONLY on
   measured things (the manifest diff and the map's imports in the change); spec words are held only in a structured `approach:`
   field, never in free prose (synonyms evade prose matching, and "we do not use X" would be refused falsely). A decision may EMIT
   its rule in the form an existing tool in the project already reads (a later task, W23-R7b).
8. **The expert challenge's refusals apply to `design: full` tasks and are notes elsewhere (R9).** For a `full` task the
   deterministic refusals hold (a scale assertion with no number from the R2 block: (c); a technique with no baseline: (b); no "what
   breaks first": (f)); for the other tasks the same findings are shown as notes. The structured `scale:` and `breaks first:`
   fields that `full` tasks must carry are the checks whatever the prose says; the model's answers to the seven questions are
   findings of the review step (decision 2).
9. **The measurement (R6) is the second slice, with the corrections found.** When built it measures child processes (the standard
   library's `resource` with RUSAGE_CHILDREN, or the child's own peak), carries in R2 the data's DISTRIBUTION (skew, key cardinality,
   null rate) as fields the generator records, repeats at least three times and reports the spread (and refuses a winner inside the
   noise), and has its METHOD approved BEFORE the run, not after the numbers. Until then "the owner can ask for a measurement" is a
   plain task the owner opens.
10. **Imports map to packages by what the build can show, in this order (L2).** An imported package is mapped to its artifact FIRST
   from the build's own RESOLVED CLASSPATH where the build tool can list it (the package lists of the jars it resolved), ELSE from an
   alias table in the pack, ELSE "unknown". The resolved classpath exists only after a build: when no build has run the order is the
   alias table, then unknown, and the page shows "classpath not read". The undeclared list is split into FOUR classes and only the
   last is a finding: (1) STANDARD LIBRARY (a list the kit ships: `sys.stdlib_module_names` needs Python 3.10 and the floor is 3.9;
   one for the JDK and Scala's own, one for the runtime builtins of Node); (2) TRANSITIVE (the lock file names the package as a
   dependency of another); (3) PROJECT ALIAS (tsconfig `paths`, a Python source root, a workspace package); (4) UNKNOWN. The group
   id and the package differ often (a collections library whose group is `com.google.guava` and whose package is
   `com.google.common`; Kotlin's standard library; Akka, cats, ZIO and Lombok), and Python namespace packages
   (`google.cloud.storage`, `azure.storage.blob`) defeat a normalised name; the alias table starts with the common mismatches and is
   NOT claimed complete; the real run (L9) reports the share of imports in each class per ecosystem.

**The hand-written TOML reader fails closed.** It never evaluates anything. Any construct outside the supported subset INSIDE a
dependency table (a multi-line array it does not handle, an inline table, a dotted or quoted key, a requirement string with
extras and markers such as `pkg[extra]>=1; python_version<"3.11"`) makes the WHOLE file "cannot read", never a partial list (a
partial list would create false "undeclared" findings). Test: comments holding brackets and quotes do not confuse it; a marker
string is read or the file is refused whole.

**Prior art, corrected (from reviewer 2's general knowledge, not looked up).** Enforcing dependency and architecture decisions by rule
exists and is mature (banned-dependency rules in build tools, such as Maven's enforcer and cargo-deny; restricted-import rules
in linters, such as ESLint's no-restricted-imports, import-linter for Python and dependency-cruiser for JavaScript;
architecture rules written as tests, such as ArchUnit for Java). What is different here, stated narrowly: the decision comes out of
the factory's own APPROVED research, and the SAME record feeds the plan, the spec and the merge; R7 may also emit rules in those
tools' formats where a project already uses them (W23-R7b). The 2011 form of decision records and the quality-attribute method
from a software-engineering institute (around 2000) stand as described in the prior-art section.

### The two slices (the sixth landing builds in two)

- **Slice one:** W23-L1, L2, L3, **L3b** (it stays: it is the owner's own example and costs one research run), L4 to L6, W23-R1 to R4,
  **R5 as ONE steelman pass shown to the owner (no loop)**, R7, R8, and R9 (decision 8). Part C is its own design below and is sliced by
  its own spikes (C9).
- **Slice two, built only after slice one has run on a real project:** R6, the measurement card (decision 9), and anything slice
  one's real run shows is missing.

## What the owner needs, in plain words

A large project leans on many open-source libraries and frameworks. Today the kit reads only the project's own files:
it does not know which libraries the project uses, where and for what; it cannot see three libraries doing one job (three
graph libraries behind one knowledge feature); it knows nothing of what a data job (Spark, Flink and the like) reads and
writes; and nothing makes an agent look for the right existing library, or the right way to use one, before it writes
its own.

## What exists today (read before designing; file:line at the head)

- The code map records every import and says how it resolved: `file`, `external` (a library: nothing in the project has
  that name) or `unresolved` (scripts/codemap/resolve.py:2, :93, :160, :321); the share is counted per language
  (codemap/assemble.py:199). So the kit already knows WHICH module names each file imports from outside the project; it
  does not know which declared package they belong to, nor the version.
- Lock files are known as a class (readers/langs.py `LOCK_FILES`; `sfk.common.generated_or_copied`): they are left out of
  size counts, never read for content.
- A pack (docs/PACKS.md) is text under `.factory/packs/<name>/`; its six parts include `conventions` (text read into the
  prompts of the roles that write a spec or code, with `paths:`/`from:`, at most 60 lines each and 12,000 characters in all;
  docs/PACKS.md:60-70), `profiles` and `servers`. A pack can add a rule only through the parts that cannot take a check away.
- The roles table (sfk/common.py:37) and the jobs (JOB_OF_ROLE, common.py:531) decide which side and which model run a role;
  the two families check each other; a model's text is never read by a decision (W22-N4).
- The plan check holds task paths against the map (sfk/codemap.py `plan_problems`) and notes what a task covers; the spec
  check and the merge job read a change's files. A change to a manifest is an ordinary changed file: nothing reads WHAT it
  adds.

## The four ideas, and the line each one keeps

1. **Measure what can be measured; say "cannot tell" for the rest.** Declared packages and versions come from manifests;
   use comes from the map's imports; overlap in purpose is a measured fact ONLY where the kit has a list it can point at
   (a curated group in a pack, owner-approved). Anything else is a question for research, never a guess.
2. **A research answer is evidence, not a decision.** The research role writes a comparison with quoted, dated sources; the
   kit verifies what it can; the owner approves the choice on the page; only then does it become a convention.
3. **Knowledge of a framework is a pack, not core.** Rules read what text can show (a literal path, a topic name); what
   they cannot read is said as such and left to the analysis role, labelled.
4. **The flow uses only what is measured or owner-approved.** The plan check, the spec check and the merge job use the
   library picture and approved conventions; nothing a model wrote decides.

Constraints that shape the design: standard library only, and Python 3.9 is the kit's stated floor, so there is NO
`tomllib` (3.11+): TOML files (pyproject.toml, Cargo.toml) are read by a small hand-written reader for the fields needed
(dependency tables), and any file it cannot read is said, never guessed. Build scripts that are code (build.gradle,
build.sbt) are NEVER executed: only the declarations that can be read as text are taken, and a version held in a variable
is "version not stated here", not a guess.

## Tasks (W23-L1 .. W23-L9, with L3b)

Every task: a test through the real entry, a removal proof, "demo ok", and a pass from a reviewer who is not its builder;
a task that adds to the core says what it took out. New package `scripts/libraries/` (name and first ceiling decided by
the owner before L1 lands; my estimate 800 to 1,000 lines); nothing in the deciding set (grade, gates, risk, scope, reach,
trace, approvals) imports anything a model wrote; the merge job and the spec check import only the MEASURED part
(`libraries.picture`), held by the same static import test as W22-N4.

- **W23-L1 (the manifests).** `factory libs show [--at <commit>]` reads, from git's objects at one commit (as the map is
  read, never the working tree), each manifest of the project and, where a lock file is beside it, the locked version:
  package.json (+ package-lock.json, yarn.lock, pnpm-lock.yaml), pyproject.toml, requirements*.txt, Pipfile, poetry.lock,
  pom.xml, build.gradle(.kts), build.sbt, go.mod/go.sum, Cargo.toml/Cargo.lock. It records for each declared package:
  ecosystem, name as declared, version or range as declared, locked version when a lock file gives it, direct or
  transitive (only where the lock file says), the manifest and the line. Kept in `.factory/state/libraries/<commit>/`
  (never landed), a pure function of the commit like the map. Tests: a fixture project per ecosystem with a known
  answer (names, versions, direct versus transitive); a manifest it cannot read is listed as such with the reason; a
  version held in a variable is "not stated"; the same commit gives the same bytes; a manifest in a vendored folder is left
  out like the map leaves vendored code out. Removal proof: drop the lock-file read and the locked version disappears.
  Not built: resolving a build script by running it; a package manager's own resolution (no network, nothing is run).
- **W23-L2 (use, by area).** Joins L1 to the map: for each area, which declared packages its files import, how many files
  and how many lines of code import them ("heavily" is a count and a share of the area's files, not an adjective). The
  mapping from an import to a declared package is DETERMINISTIC and said: JavaScript and TypeScript by package name
  (scoped names whole); Java, Kotlin and Scala by the longest declared group-id prefix of the imported package
  (`org.apache.spark.sql` belongs to group `org.apache.spark`); Go by module path prefix; Rust by crate name;
  Python by normalised distribution name, plus a small alias table kept in a pack (`yaml` is `PyYAML`, `cv2` is
  `opencv-python`) because an import name is not a distribution name and the kit cannot see site-packages. An import that
  matches no declared package is reported as "imported, no declared package found" (a finding in itself: an undeclared
  dependency); a declared package no file imports is "declared, never imported" (it may be a plugin or a tool: said as a
  question, not as waste). Tests: a fixture with each ecosystem; the alias table moves `yaml` to `PyYAML` and without it
  `yaml` is in the undeclared list; a package imported in two areas is counted in both. Removal proof: drop the prefix rule
  and the Spark imports become undeclared.
- **W23-L3 (overlap, only where it can be known).** A pack part `libraries/<group>.json`: `{"job": "graphs", "packages":
  ["networkx", "igraph", "graph-tool", "jgrapht-core"]}`: a curated, owner-approved list of packages that do the same job
  (the kit ships NO opinions: the owner's pack, or an example pack, carries them). The picture then says, measured: "three
  packages of the group graphs are declared (networkx 3.2, igraph 0.10, jgrapht-core 1.5) and imported by these areas".
  Where no group names them the picture says nothing about overlap and says that it does not know. Optional second
  measured signal (opt in, flagged "a hint"): two packages whose import lists in one area are a known interface pair is
  NOT attempted (it would be a guess). Tests: a group of three declared packages gives the sentence with the right areas;
  a package outside every group is silent; a group of one is silent. Removal proof: ignore the group and the sentence
  disappears. Not built: finding overlap by name similarity, by description or by a model.
- **W23-L3b (SLICE ONE; the library review: proposing overlap nobody has noticed yet).** The owner's own example (three graph
  libraries behind one feature) is the case where no curated group exists yet. `factory libs review` (asked for by the
  owner, and OFFERED ONCE by set-up or adoption on a project that declares more than a threshold of packages, with the
  cost said first: one research run on the subscription) asks the researcher (L4) to read the library picture (L1, L2)
  and PROPOSE overlap groups. Each proposal is a question on the page, never a fact in the map: the proposed group; for
  each member its own one-line description quoted from its registry page (the page's text, read and checked by L5: the
  quoted line must be on the page), its declared version and the areas that use it (copied from L2's output, not
  retyped). The owner either APPROVES a group (the kit opens a pack change adding `libraries/<group>.json`, the curated
  group L3 reads) or DISMISSES it (remembered in the page's records so it is never asked again; a new member in a
  dismissed group is a new proposal). From an approved group the owner can raise the question "which one stays" (L4). The
  rule that holds all of it: THE KIT NEVER STATES AN OVERLAP THAT IS NOT IN AN APPROVED GROUP: until approval a
  proposal is shown only as "the researcher suggests ... (not checked by the kit)". Tests with a stand-in tool and a stub
  registry: a proposal whose quoted description is not on the registry page is refused before it reaches the owner; an
  approved proposal opens the pack change and L3 then states the overlap; an unapproved one is never stated by L3, the
  picture or a prompt; a dismissed group is not offered again at the next review; the review offered once by set-up is
  not offered a second time. Removal proofs. Not built: ranking, merging or choosing; a review that runs without being asked
  or offered.
- **W23-L4 (the research role).** A new role `researcher` and job `research` (side and model chosen like any job; the
  model tools are the subscriptions the owner already has; nothing here pays for an API). It is asked a QUESTION, and the
  owner never has to type it: HOW A QUESTION IS RAISED is that the PLANNER (while it cuts tasks) or the SPEC WRITER (while it
  writes a spec) names an OPEN CHOICE as a line `Question: library: <the question>` whenever its task needs a library
  or a way of using one that no approved convention or declared package already settles (their prompts are told to
  look at the library picture and the conventions first, and to ask instead of writing their own: this is the "right use of
  libraries" trigger); the owner's `factory libs ask "<question>"` and L3b's "which one stays" raise the same line. The
  plan check lists every open question; A TASK THAT RAISED AN OPEN LIBRARY QUESTION WAITS until the question is answered (the
  research change is approved and its convention landed) or WAIVED by the owner on the page (a waiver is recorded with
  who and when, and the task then goes on without a convention); the other tasks of the plan are approved (decision 6); a spec
  naming an open question is held the same way. It may use the model tool's own web
  reading; the kit does not fetch pages for it. It writes ONE file through the same door as the lessons change (a pull
  request `docs/research/<question-id>.md` the owner approves): the question; the project's library picture for the
  areas concerned (L1 to L3b, pasted from the kit's own output, not retyped); each option as `{package, version, licence,
  last release, the source page, the date it was read, one quoted line from that page}`; a recommendation; and what it could
  not find. The file starts with the W22-N4 label ("written by a model; evidence, not a decision"). Tests with a stand-in
  tool: a well-formed answer opens the change; an option with no source or no quote is refused; the answer cannot carry a
  secret (the same scan as every outgoing text); the role has no write access to the pack. Removal proofs. Not built: a
  role that decides, or one that changes a manifest.
- **W23-L5 (what the kit can verify, on request, never in the merge job).** `factory libs verify <research file>`: for each
  option the kit checks, with its own bounded reads of the registries' public JSON (npm, PyPI, Maven Central, crates.io, the
  Go proxy; exact hosts listed in the pack or settings, timeouts and byte limits, no secrets, no redirects off the list):
  that the package exists at that version, its declared licence, the date of its last release, and that the quoted line is on
  the page named (the same check as the trace's quote check: the page's text contains the line). The result is written beside
  the research file as `verified`, `not found` or `could not be reached`; a failing check is shown to the owner next to the
  option. It runs on the owner's or the maintainer's machine when asked; the merge job never reaches the network for it, and
  nothing here decides. Tests: a stub registry served from a local port (no real network) for each ecosystem: found,
  missing, wrong version; a page that lacks the quote; a host not on the list is refused; a timeout says "could not be
  reached". Removal proofs. Real run only: the registries' real answers and rate limits.
- **W23-L6 (the choice becomes a convention).** On the owner's approval of a research change on the page (the approval
  flow the kit already has for a plan or a lessons change), the kit opens a SECOND change in the project's pack:
  `conventions/libraries-<job>.md` with a machine-readable first block `use: networkx` `retire: igraph, graph-tool`
  `for: graphs` `decided: <date>, by <owner>, research <id>` and NOTHING ELSE the research wrote: its text is generated from the
  block in fixed kit sentences (decision 1), any prose is the owner's own typing, and builders are told it (the pack conventions
  already reach the prompts of the roles that write a spec or code). "Retire" means "do not add, do not extend":
  it is not a rewrite order. The change goes through the pack's own rules (who may change a pack, docs/PACKS.md). Tests:
  an approved research change opens the convention change with the block; an unapproved one opens nothing; the block that
  names a package no manifest declares is accepted (use) but flagged. Removal proof: skip the approval check and the
  convention opens without the owner.
- **W23-L7 (framework knowledge as a pack part).** A new pack part `frameworks/<name>.json` that says how to READ a framework's
  jobs: `detect` (declared packages and import prefixes that mark a project or an area as using it), `reads` and `writes`
  (patterns over the text of a code file, each with the kind of thing it names: path, table, topic, and the capture group
  that holds the name), `tests` (how its jobs are tested: a hint for the gate profile and the test finder), `servers` (what
  must be running; the existing pack servers part). Shipped as EXAMPLES, in the kit's `packs/` examples, for data
  processing: Spark (batch: `spark.read.<format>(...).load("<path>")`, `.table("<t>")`, `df.write...save("<path>")`,
  `.saveAsTable("<t>")`, `.insertInto("<t>")`) and Flink (`KafkaSource.builder()...setTopics("<t>")`, `FileSource.forRecordStreamFormat(..., new
  Path("<path>"))`, `.sinkTo(...)`). The map's slice and `plan brief` then say, for an area that matches: "this area is a Spark
  job: reads s3a://raw/events (Ingest.scala:41), writes db.sessions (Sessions.scala:77)", each with its line, as measured
  text. WHAT RULES CAN READ: a literal in the call. WHAT THEY CANNOT: a name held in a variable or read from configuration, an SQL
  string assembled at run time, a job defined in a notebook or by a framework's DSL file the reader does not know, and what
  a library does inside a call. Those are said as "reads or writes something the reader cannot name (Ingest.scala:52)", and
  they are where the analysis role (W22) may add a labelled, quoted-line description, never a fact. Tests: a fixture Spark
  job with literal paths gives the right reads and writes with lines; a path from a variable is listed as "cannot name"; a
  pack part with a bad pattern is refused by `pack check`; the shipped examples pass their own fixtures. Removal proof for
  each pattern. Not built: running a job, reading its plan, lineage by execution, a catalogue of every framework.
- **W23-L8 (how it reaches the flow).** (a) The agent's prompt section "Libraries" (after the measured slice, like the W22
  orientation): the packages its area imports, by use, the approved conventions that apply to it, and for a data job its reads
  and writes; labelled measured or approved. (b) The PLAN check: a task that names a library (an optional `libraries` list on
  the task) that is not in the project's picture gets the note "the project does not declare <X>: adding it needs a
  decision"; a task for a job a convention settles that names a retired package is refused naming the convention. (c) The
  SPEC check and the MERGE JOB: the diff of the manifests between main and the change is read (L1 on both sides, a pure
  function of two commits); a package ADDED that belongs to a convention's retired set, or that joins a curated group already
  covered by an approved `use:`, is refused with the convention named ("the project settled graphs on networkx (decided
  <date>); igraph is being retired"); a package added with no convention is let through and put on the page as "new
  dependency: <name> <version>, licence <as declared>" so the owner sees it. Only measured facts and owner-approved
  conventions decide here; a research file never does. Tests through the real merge job's grade on a change that adds
  igraph: refused naming the convention; the same change before the convention is approved: let through and noted; a version
  bump of an existing package is not "adding". Removal proofs. Core: about 12 lines (the manifest-diff hook in the spec
  check and the merge job, the `libraries` task field in the plan check), the rest in `scripts/libraries/`.
- **W23-L9 (what only a real run shows, and the page).** `factory libs` lines on the page: counts of declared and undeclared
  packages, groups with more than one member, the data jobs found. A recorded run on two real projects (one Python or
  JavaScript, one Scala/Spark, 100k lines or more, subscriptions only): the share of imports mapped to a declared package
  per ecosystem (the alias table's gaps), how many of 30 hand-checked "reads and writes" lines are right and how many
  are missed as "cannot name", how often a research answer's quote is on its page (L5), whether builders with the
  Libraries section reuse the settled library more often than without it (same spec planned twice), and what a retire
  convention costs in refused changes that were fine. The design is not called good before that run.

## What it deliberately leaves out, and says so

- Choosing libraries without the owner; any decision from a model's text.
- Upgrading or pinning dependencies; reading a vulnerability database; licence law (the licence is shown as declared, not
  judged).
- Running a build or a package manager; resolving a build script (a version held in a variable is "not stated").
- Overlap by similarity (names, descriptions, a model): only a curated, owner-approved group counts as measured.
- Executing or planning a data job; lineage by running it; every framework: two examples, and the pack part for the team's own.
- Anything paid: the research uses the model tools the owner already has; the kit's registry reads are public JSON.

## Order and cost

L1, then L2 and L3 (measured, no model), then L7 (a pack part, the examples), then L8 (the flow, with its tests), then
L4, L5, L6 (the research path: model-written, so after the W22 guards exist), then L9 (the real run). Core: about 20 lines,
all hooks (the role and job table entries 4, the settings rows 4, the manifest-diff check 8, the plan check field 4); the
rest in `scripts/libraries/` and the pack reader's new part (teampack holds 689 of 1,000 now, so the pack part's reader
fits there). A research question is one agent run on the subscription, bounded by the same per-day cap as W22-N5; the
registry reads are bounded by host list, timeout and bytes.

---

# Part R: a RESEARCH AND DESIGN STAGE of the flow (W23-R1 .. R9), design only

The owner's words (cleaned): this must be powerful in the PRD, the tasks and the task specs; it comes out of the code index
if code exists, else out of proper research, papers and open-source libraries, based on size, memory, severity and whatever
else is needed; we always come up with techniques, algorithms, approaches and libraries; we are at the forefront of
research to make this scalable; design for scale and simplicity, not complicating; steelman it and push its limits.

So part L's researcher (L4) is not a side door for library questions: it is one stage of the flow, "research and design",
that the PRD/plan and every task's spec pass through in proportion to what is at stake. Part L's pieces are the inputs
(the library picture, conventions, the verifier) and the output door (a decision the checks enforce).

## What it keeps from part L, and the one rule that matters most

A model's research is EVIDENCE, never a decision; every model-written paragraph is labelled (W22-N4); the owner decides;
nothing that decides (grade, gates, risk, scope, approvals) reads the model's text. What is new in part R: the stage
starts from numbers, reads the project before the world, asks a second family to argue against the first, measures when
it can, and ends in a decision record that deterministic checks hold the spec to where they can, and says where they
cannot.

## Tasks

- **W23-R1 (when a design question is raised, in proportion).** Every task carries `design: none | light | full` with a
  one-line reason, written by the planner and held by the PLAN CHECK against MEASURED weights, so it cannot be lowered to
  get through: a task is at least `light` when it changes more than N lines of existing code across more than one area (the
  map's own count) or adds a package; at least `full` when the trace says `nothing_exists` for a requirement (new ground),
  when the requirement names scale in its words (a number with "per second", "million", "GB", "latency", "concurrent": a
  fixed list of patterns, owner-extendable in a pack), when the risk policy marks the task risky, or when the task touches a
  data job (L7). `none` is accepted for the rest. `light` means the spec states its approach and what it rejected, in the
  spec's own text (a checked heading, no research run). `full` means a design question is raised (L4's line `Question:
  design: <the question>`), the stage below runs, and the task's spec may not be written until the decision is approved or
  waived. The PRD gets the same at its level: a requirement for something new or at scale raises a question at plan time (the
  tasks that raised it wait; the rest of the plan is approved: decision 6). Tests: a task marked `none` that the measured weights say is `full` is refused by the
  plan check naming the weight; `nothing_exists` forces `full`; a named scale word forces `full`; a trivial task raises no
  question; a waived question is recorded with who and when. Removal proofs. Core: about 8 lines in the plan check (the
  field and the weights come from the map and the trace that already exist).
- **W23-R2 (the inputs, in numbers, before any option).** Each design question starts with a CONSTRAINTS block that the kit
  assembles and the owner completes: data size, memory budget, latency or throughput target, growth over time, how bad a
  failure is, the machine it runs on, the people who run it. Values the kit can measure are filled from the code index
  (lines, files, languages, who imports the area; with the analysis on, labelled orientation) and marked `measured`; the
  rest are `stated by the owner` or `not stated`. "Not stated" is shown as a QUESTION TO THE OWNER, batched, and a `full`
  design question is not researched until the figures that decide the outcome are given or waived (a waiver says "design
  for the stated defaults" and the defaults are written into the block, e.g. "assume 10x growth in 3 years"). The researcher
  may not invent a number: a number without a source is struck by the check (below). Tests: a block with an unstated memory
  limit puts a question on the page and holds the research; a number the researcher adds with no owner statement or
  measurement is refused. Removal proofs. Not built: reading production metrics; the owner states them.
- **W23-R3 (two sources, in this order, each cited so the kit can verify it).** FIRST the project: the code index and the
  library picture say what the project already does for this need (where, with which library, how heavily); a design that
  re-implements what an approved library or an existing module already does is refused by the stage's own output check unless
  it says why (reuse beats new). With the analysis on, `map ask` (W22-N8) is one of the project's own sources, its hits
  shown as hits. THEN the outside, only when the project does not settle it (and FIRST, when no code exists yet: the stage says
  "no code to read" and starts from the world): papers and open-source projects, each cited as the kit can check:
  a PAPER by its identifier (arXiv id or DOI) plus one quoted line that the kit finds on the paper's abstract or full page;
  a PROJECT by its registry or repository page (licence, last release, size, as L5 reads them) plus a quoted line of its
  own description. The verifier (L5 extended: arXiv and DOI resolvers, repository pages, on a host allowlist, bounded,
  public pages only, run on request and in the stage, never in the merge job) STRIKES a citation it cannot verify before the
  owner sees it, and the owner is told how many were struck. What "verified" means is stated everywhere it is shown: the
  source exists and says the quoted words; it does NOT mean the source supports the conclusion drawn. Tests with a stub
  of each host: a real identifier with its line is kept; an identifier that resolves to another title, a line not on the
  page, a host off the list: each struck; the count of struck citations is shown. Removal proofs. Real run only: the real
  resolvers' answers, their rate limits and what fraction of a model's citations survive.
- **W23-R4 (the output: few options, the simplest as the labelled recommendation).** Two to four options. For each: what it costs AT THE
  STATED SCALE (time, memory, storage, the arithmetic written out from the R2 numbers, so a reader can redo it), what it
  needs (libraries, services, skills), WHAT BREAKS FIRST as the numbers grow and at what size, and how hard it is to RUN and
  to change later (the complexity the team carries). The RECOMMENDATION is the SIMPLEST option, as the kit computes it (decision 4), that meets the
  stated numbers with a stated margin; a newer or more advanced technique is recommended only where it beats the simple one
  on a stated constraint, and the evidence is shown (a cited benchmark with its conditions, or a measurement from R6) next
  to the sentence "the simple option fails here because ...". A recommendation that is not the simplest by the kit's tuple is shown with that sentence and an
  evidence item, and the kit refuses any cost figure it cannot recompute (decision 4). Tests: an answer recommending the complex
  option with no stated failure of the simple one is shown with the tuple beside it and flagged; a cost with no derivation is
  refused; two options that both meet the numbers: the simpler by the tuple is the recommendation, the owner chooses. Removal
  proofs. This is how "design for scale and simplicity, not complicating" is held: it is the labelled recommendation (decision 4), and leaving
  it needs a stated reason.
- **W23-R5 (steelman, by the other family).** Before the owner sees the answer, the OTHER model family (agents.other_family_cfg,
  as in W22-N3) is given the answer and the verified sources and asked to write, for EACH rejected option, the strongest case
  for it, and for the recommendation the strongest case against it, in the same format (cost at scale, breaks first), citing
  only verified sources. It may not add a recommendation. The owner sees: the answer, the strongest counter-case for each
  option, and what survives (a counter-case whose cited source was struck is shown struck). It is ONE pass, shown (decision 2): the
  counter-case is a finding of the review step the kit already has, never a loop of its own. Tests with stand-in tools: a
  counter-case citing a struck source is marked; the second family cannot add an option; the counter-case is shown to the
  owner, not hidden, and no extra round is created. Removal proofs. Cost: two runs, counted against the per-day cap.
- **W23-R6 (SLICE TWO; measure, do not only cite: the spike).** When two options are close on a stated constraint and the measure can be
  taken, a SPIKE CARD (a card kind with a time box and a size box, in the sandbox, its code never landed) is raised: an agent
  writes a small script that generates data of the STATED SHAPE (synthetic, from the R2 numbers; never production data) and
  runs the options on it at two or three sizes, recording wall time, peak memory (the standard library's `resource`) and
  the growth between sizes, to a file; a second pair of eyes (the checker role) reads the method before the numbers are
  trusted. The result is shown as "measured here, on this machine, with this data, on this date", never as the
  production answer. WHEN A SPIKE IS WORTH ITS COST: two options within a factor of about three on a decisive constraint,
  AND being wrong is expensive to reverse, AND data of that shape can be generated; WHEN NOT: one option dominates by a
  verified source or by arithmetic, or the choice is cheap to reverse, or the shape cannot be generated honestly; the answer
  says which it judged and why, and the owner can ask for a spike either way. Tests with a stand-in tool: a spike card that
  writes numbers for both options at two sizes is accepted; one with no growth between sizes is refused as not showing
  scale; production data in the script is refused by the scan; the numbers carry the "measured here" label. Removal proofs.
  Real run only: how well sandbox timings predict the owner's machine (said, not assumed).
- **W23-R7 (the decision, enforced where it can be).** The owner approves the answer (or one option, or a changed one) on the
  page; the kit opens a DESIGN DECISION change `docs/design/<id>.md` with a machine block: `decision: <one line>`,
  `applies to: <paths or task ids>`, `requires: <libraries, modules, named techniques>`, `forbids: <libraries, named
  techniques>`, `numbers: <the R2 block>`, `evidence: <ids of verified sources and measurements>`, `decided: <date, by
  whom>`, `reopen: only with new evidence`. WHAT THE CHECKS CAN HOLD, deterministically: the manifest diff (L8) refuses a
  forbidden or retired package; the spec check refuses a spec for a `full` task that does not carry `decision: <id>` or
  whose structured `approach:` field names a forbidden term of the block (decision 7); the plan check refuses a task that overlaps a decision's paths
  without citing it. WHAT THEY CANNOT: whether a spec's approach really IS the decided algorithm when it names none of the
  words; that is put to the SPEC REVIEWER (a model family) as a stated question, "does this spec follow decision <id>?", and
  shown as a finding labelled as a model's judgement, never as a gate. A decision is REOPENED only by a new design
  question that cites the old id and carries NEW evidence (a source or measurement not in the old block); a question with
  nothing new is refused; the old decision stays in force until the new one is approved. Tests through the real plan check,
  spec check and merge job: each deterministic refusal; the reviewer question present and labelled; a reopen with no new
  evidence refused; an approved reopen replaces the block and keeps the old one in history. Removal proofs. Core: about 12
  lines (the `design` and `decision` fields in the plan and spec checks, the manifest diff already counted in L8).
- **W23-R8 (cost, limits, and what the kit says honestly).** A `full` design question costs: one researcher run, one
  steelman run (other family), at most one revision, the verifier's public reads (no model), optionally one spike card (a
  builder run and a checker run). Bounded by the same per-day cap as the analysis (W22-N5) and a per-plan ceiling
  (`research_questions_per_plan`); the stage tells the owner before it starts how many full questions the plan raises and
  roughly what that is on their subscription (runs, hours), and the owner may waive or defer any. On a large project the
  weights keep the number of `full` tasks small by design (a minority of tasks; the real run measures the share).
  WHAT THE KIT SAYS EVERYWHERE THIS IS SHOWN, AND SAYS PLAINLY: NO PROCESS MAKES A SPEC BEYOND DOUBT. What this stage and R9 do is
  make every claim carry its evidence and put every doubt a demanding reader would raise BEFORE the owner approves, so the
  owner approves with the doubts in front of them. A model's research can be wrong; verified citations prove the source exists and
  says the quoted words, not that the conclusion is right; a spike is one measurement on one machine; the decision is the owner's.
  What only a real run shows: the share of citations that survive verification; whether the steelman changes a
  recommendation or only restates it (count of cases where the owner's choice differed after reading it); how often the owner
  chooses other than the labelled recommendation of R4 (the owner's choices are recorded); how well spike numbers predicted a later
  production figure; how many tasks the weights mark `full` on two real projects and what the stage cost; and whether
  specs written after a decision follow it more often than without (the same task planned twice).

- **W23-R9 (the expert challenge: the bar a spec must clear).** The owner's bar: the approach in a functional or technical spec
  should stand up when one of the most demanding practitioners of the field reads it: cutting edge where that earns its place,
  nothing in it open to an easy doubt. It is written as a RUBRIC, never as a named person (no real person's name goes in the
  kit, in a prompt, in a page or in a test). The spec's review gains a step in which the REVIEWING side (the other model family,
  as in W22-N3 and R5) reads the spec as the hardest expert reader would and must answer, each in ONE sentence with a pointer
  into the spec (a heading or a line) or the word "missing": (a) what is the simplest thing that could work, and why is
  this not it; (b) what is the baseline, and by what number does this beat it, measured or cited; (c) does it meet the stated
  constraints at the stated scale, shown by arithmetic or a measurement, not by adjectives; (d) what would you delete from this
  design and lose nothing; (e) what is new here, and is the newness needed or is it fashion; (f) what breaks first, and how
  would we know; (g) what does the spec not know, said plainly. HOW MUCH, in proportion (R1): a `full` task answers all seven;
  a `light` task answers (a), (c), (f) and (g); a small task (`none`) answers (a), (c) and (g). WHAT IS DETERMINISTIC AND WHAT
  IS NOT: the kit holds, without a model, the cheap and decisive part: a spec that asserts scale, speed, memory or a
  growth in words ("scales", "fast", "millions", "low latency", an algorithmic class) with NO NUMBER next to it from the
  constraints block (R2) is refused naming (c); a spec that adds a technique, library or structure that the decision record
  or the library picture does not already contain, with no BASELINE (a named alternative and a number or a citation), is
  refused naming (b); a `full` spec with no stated "what breaks first" is refused naming (f). The model's answers to (a),
  (d), (e) are a labelled review: a "missing" or an answer that only restates the spec's own claim is a finding. The model's findings are findings of the
  existing review step (decision 2): they ride the review rounds the kit already counts, then a person, and a small task's
  findings are shown and do not hold it. THE OWNER SEES it beside the spec on the page, in plain words: the seven
  questions, each with the reviewer's one sentence and the pointer, "missing" shown in plain words as "the spec does not say",
  and the deterministic refusals named. Tests through the real spec check and review with stand-in tools: a spec saying
  "scales to millions of rows" with no number is refused naming (c) when the task is `design: full` (a note on the others); a spec adding a graph library with no baseline is refused
  naming (b) when `full` (a note on the others); a "missing" on a risky spec is a finding of the review step (bounded rounds, then a person), on a small spec the same finding is shown and does not hold it; a
  rubric answer with no pointer is treated as "missing"; no real person's name appears in the rubric, the prompt or the page (the
  published-words test scans for it); the page shows all seven answers in plain words. Removal proofs for each refusal. Not built:
  proving a spec correct; a score; a rubric that a model can pass by restating the spec (the pointer and the deterministic
  parts are what keep that honest, and the real run measures how often the reviewer found a real gap).

## Steelman AGAINST this stage (taken seriously, because the owner asked to push its limits)

- **Process weight.** If every task pays for research, the flow slows to a crawl and owners waive everything. Answer: the
  weights are measured and proportional; `none` is the common case; waiving is recorded and cheap; the cost is told first.
- **False authority.** A well-formatted, cited report reads as truth. Answer: the label, the "verified means exists and
  says" sentence, the struck-citation count, and the second family's counter-case shown beside it; the decision is the
  owner's; an unverifiable claim never reaches them.
- **Anchoring on the literature.** Papers measure other workloads; "state of the art" is often wrong at the owner's scale or
  too complex to run. Answer: the numbers come first (R2), the simplest option meeting them is the labelled recommendation (R4), a newer
  technique needs a stated failure of the simple one and evidence at the owner's shape, and a spike measures when close.
- **A decision that goes stale.** The numbers change, a better library appears. Answer: `reopen` with new evidence is a
  first-class, cheap path; decisions carry their numbers and date, and a drift (the measured size of the area now far above the
  decided numbers, from the map) is shown as a note on the page, never silently acted on.
- **Hidden model dependence.** The checks hold what is deterministic and say what is not (R7); nothing the stage writes is
  read by a gate.
- **Over-engineering by the stage itself.** It is a design stage that can say "the project already settles this" (R3) and
  "no design needed" (R1); the labelled recommendation of R4 (decision 4) is its own guard.

## Prior art, and what is different here

(From general knowledge of these practices, not looked up in this session: reviewer 2 should correct any claim below.)

- **Architecture decision records** (the short, dated records of a decision with its context and consequences, a form
  published in 2011 and followed by several templates) and **design docs and proposal processes** (the alternatives-considered
  sections of the proposal processes of well-known language projects, the design documents common in large companies):
  they record and review a decision, written and judged by people; citations are whatever the author gives; nothing
  checks that a later change follows the decision, except a reviewer's memory.
- **Spikes** in agile practice (a time-boxed experiment to answer a technical question) and **quality-attribute analysis**
  methods (a published method for weighing an architecture, which starts from stated quality-attribute scenarios, such as a latency target under a load):
  they argue for starting from stated numbers and for measuring, which part R adopts; they are manual workflows.
- **Published agent systems** as I know them: "deep research" style agents that write long cited reports from the web, and coding
  agents with a planning mode that shows a plan before it acts. Their reports are not, as far as I know, verified citation
  by citation by the host system; the plan is a message in a session, not a recorded, owner-approved decision that later
  checks enforce; they have no second model family argue against the first by design.
- **What is different here:** (1) the stage starts from numbers and from the project's own index before the world, and
  makes "not stated" a question; (2) citations are verified for existence and for the quoted words, and struck before the
  owner sees them; (3) a second family steelmans and the survivors are shown; (4) a spike measures when options are close;
  (5) the simplest option meeting the numbers is the recommendation and complexity needs a stated reason; (6) the decision is a
  record with a machine block that deterministic checks enforce (manifest diff, spec fields, plan check) and a labelled
  model question where they cannot; (7) reopening needs new evidence; (8) everything is proportional to risk, measured by the
  map and the trace, so a trivial task pays nothing.

## What part R leaves out, and says so

Choosing without the owner; reading production metrics or logs; a cost in money (a subscription has none); searching the web
from the kit itself (the model tools read pages; the kit's own reads are a fixed, public, allowlisted set for verification);
proving a recommendation correct; enforcing an algorithm choice by understanding code (only by named terms, fields and the
labelled reviewer question).

## Order and core (additions)

R1 and R2 first (the weights and the numbers; no model), R3's verifier next (with L5), then R4 (the output check), R5, R7,
R9 (its deterministic refusals right after R2 and R4, the reviewer's questions with R5), then R6 (the spike card, the heaviest), R8's budget alongside R5, and the real run last. Core: about 20 more lines, all
hooks (the `design` and `decision` fields in the plan and spec checks 12, the question lines 4, settings rows 4); the stage
itself in a new package `scripts/research/` (the researcher, the steelman, the verifier's citation readers, the design
decision records, the spike card; my estimate 900 to 1,100 lines, ceiling for the owner), with L4 to L6 moved under it so
there is one place for model-written evidence.

---

# Part C: DEEP READING (W23-C1 .. C10), design only

The owner's need, in the owner's words cleaned up: the languages the kit reads "by simpler rules" (JavaScript, TypeScript
and React, Java, Kotlin, Go, Rust, C, C++, C#, Ruby, PHP, Swift, Vue, Svelte) must be read in depth; the map must know WHO CALLS
WHAT, not only which file imports which; Scala's named gaps (macros, implicit resolution by type, inherited members)
must close; and the kit must understand in depth what the system's JOBS read and write (Spark, Flink, plain Scala or Python
jobs, scheduled pipelines, stream consumers). This part is a design decision made by part R's own method: constraints in
numbers, options with arithmetic, the simplest that meets the numbers as the labelled recommendation (decision 4), the facts about every named tool
verified or marked, and a steelman against it.

## C.0 What exists today (the baseline every option is measured against)

- Python is read by the standard library's parser (`readers/pyread.py`); Go, Java, Rust, Kotlin, JavaScript, TypeScript and the
  rest by regular-expression rules (`readers/rules.py`, one row per language: comment style, public-name patterns, one
  import pattern); Scala by its own rules (`readers/scala.py`); a language with no row is only counted by size
  (`codemap/INTERFACE.md`, `codemap/README.md`).
- The map records, per file, the names it defines (with lines) and what it imports, and resolves each import to `file`,
  `external` or `unresolved`; where two files could answer, it counts both as `may`. It does NOT record calls, call
  sites, references by name, or which definition a use refers to.
- Scala's named gaps (`codemap/INTERFACE.md`): "Not read: macros, implicits and givens by type, inherited or exported members,
  type-level references, names built at run time, names in strings or comments."
- Measured today (docs/LARGE-PROJECTS.md): a public project of 27,754 files built in 14.7 s with no cache and 9 s with the
  files' records reused; two other public projects (11,802 and 12,004 files) in 7.0 and 4.9 s cold, 3.1 and 3.6 s reused, the
  whole build at most 289 MB; the share of imports followed: Python 100%, TypeScript 81.3%, JavaScript 25.9%, the Scala
  imports of the large project 94.6%.
- The code map reads text from git's objects and runs nothing from the project; the core has no outside dependency; the
  kit's stated floor is Python 3.9.

## C.1 The constraints (in numbers; "not stated" where the owner has not given them)

| Constraint | Value used for this design | Source |
|---|---|---|
| Project size | up to about 1,000,000 lines and thousands to tens of thousands of files (the public project above has 27,754) | owner, and the measured runs |
| Index build | cold in minutes (target: 5 minutes at most on a laptop), per commit in under a minute for a few dozen changed files | owner ("builds in minutes, updates per commit"); the targets are to be measured, not claimed |
| Memory | a laptop: at most 2 GB for the whole build (today's peak is 289 MB) | stated here as a design number; owner may change it |
| Python floor | 3.9 for the core; no outside dependency in the core | CONTRIBUTING and the codemap README |
| Where it first runs | a laptop (the owner's machine), then a container | owner |
| What a wrong edge costs | a call edge that is wrong misleads a reader or hides a test that should run: affected-test choice must never be LESS safe than today (a `may` edge only adds) | R2 (severity) |
| Languages | the 14 named plus Scala; Vue named separately below | owner |
| Network at build time | none for the core reader; an indexer may need the project's own dependencies already installed | design rule |

## C.2 The tools the options name, and what was verified about each

Verified by a research agent on 2026-11-27, reading each tool's own public pages (repository, package registry, raw README or
source files); I did not re-read them, and reviewer 2 should re-verify any line the design rests on. What could not be
verified is marked UNVERIFIED; nothing marked so is relied on.

**Parsing library with a grammar per language (tree-sitter and its grammars).** The core library is MIT-licensed, written in
pure C and "dependency-free" by its README, with Python bindings (`py-tree-sitter`, MIT). THE CURRENT BINDING (0.27.0,
2026-11-23) REQUIRES PYTHON 3.11 OR NEWER, so it cannot run inside the kit's Python 3.9 floor; reviewer 2 re-read the registry
and saw no version that runs on 3.9 (an earlier release is listed as needing 3.10 in mirrors, not first-hand; anything
below 0.25 is UNVERIFIED). Each language grammar is its own repository and its own package, all MIT:
JavaScript (needs Python 3.10+), TypeScript with its TSX grammar, Java, Kotlin, Go (3.10+), Rust, C (3.10+), C++, C#,
Ruby, PHP (3.10+), Swift, Svelte and Scala (needs Python 3.9+ for the others). THERE IS NO `tree-sitter-vue` PACKAGE ON THE
PYTHON REGISTRY, but the bundle named next DOES carry a Vue grammar; its tags query (the symbol extraction) is "n/a" for Vue,
so VUE PARSES BUT GIVES NO SYMBOLS: symbol-level Vue is not covered. A bundle exists (`tree-sitter-language-pack`, MIT, "371
languages", Python 3.11+, wheels of 2.2 to 2.5 MB each, seven platform builds from macOS 15, manylinux_2_34 and Windows: no
musl and no older glibc). ITS OWN README SAYS PARSERS ARE FETCHED ON FIRST USE AND CACHED LOCALLY (it also has a prefetch call
and a download command): first use reaches the network and runs native code downloaded at run time, and the README shows no
checksum or pinning story (the supply rule below answers this). An older bundle (`tree-sitter-languages`, Apache-2.0, last release 2024, wheels up to
CPython 3.12, a 519 MB release) is not a candidate. The core README gives NO speed or memory figures: UNVERIFIED, to be
measured.

**Compiler- and language-server-based indexes (SCIP and its indexers).** SCIP is a language-agnostic protocol for code
indexing (Apache-2.0, a Protobuf schema, latest release 2026-09-03). Indexers, each with its own licence, release and needs:

| Indexer | Languages (own page) | Licence | Latest release read | Needs |
|---|---|---|---|---|
| scip-java | Java, Kotlin (Gradle, Maven); Scala claimed by the protocol's README but NOT in the indexer's own table: UNVERIFIED | Apache-2.0 | 2026-11-12 | a JDK 17+, the project built through its build tool; Java 17, 21 and 25 supported and 7, 8 and 11 listed unsupported in its current table (older pages and summaries still show 8 and 11; the current table wins); five `--add-exports` JVM flags are required; the Maven coordinates are now `org.scip-code:scip-java` |
| scip-typescript | TypeScript, JavaScript, Svelte | Apache-2.0 | 2026-11-10 | Node 22 or 24 and a tsconfig; warns of out-of-memory on large repos |
| scip-python | Python | MIT (a fork of a type checker) | 2026-10-22 | Node 16+ and Python 3.10+ |
| scip-clang | C, C++, CUDA | Apache-2.0 | 2026-11-24 | `compile_commands.json`, the project built first (generated headers); about 2 GB RAM per core; x86-64 Linux and arm64 macOS binaries |
| scip-ruby | Ruby | Apache-2.0 | 2026-10-22 | built on a typed Ruby checker; best on `# typed: true` files, best-effort otherwise |
| scip-dotnet | C#, Visual Basic | Apache-2.0 | 2026-10-21 | .NET 8 |
| scip-go | Go | Apache-2.0 | 2026-11-20 | the Go toolchain and go.mod |
| scip-php | PHP | MIT, a third-party project | UNVERIFIED | composer files and installed dependencies |
| rust-analyzer `scip` command | Rust | MIT and Apache-2.0 | only a nightly tag | whether it runs cargo is UNVERIFIED |
| scip-dart | listed in the protocol's README | not checked | not checked | not checked (Dart is not in scope) |
| (Swift) | NO MAINTAINED INDEXER (the protocol's README lists none; a search finds only one-star community repositories) | | | |

An older index format (LSIF): one of its indexers (for Go) is archived with the notice "use the SCIP indexer instead";
whether the format as a whole is deprecated is UNVERIFIED.

**SemanticDB (Scala).** A data model of symbols and types for Scala; produced by a compiler plugin (`semanticdb-scalac`,
enabled in sbt by one setting plus `-Yrangepos`) or by a command-line stand-in for the compiler; the project is
BSD-3-Clause, latest release 2026-09-11. Maven and Gradle enablement, Scala 3 support and whether macro-expanded code is
recorded are UNVERIFIED.

**Language servers with call hierarchy.** The language server protocol has had call hierarchy since version 3.16
(`prepareCallHierarchy`, `incomingCalls`, `outgoingCalls`). Servers verified in their own sources to implement it: the
Java server (eclipse.jdt.ls), `gopls` (Go), `clangd` (C and C++), the TypeScript server, `rust-analyzer`; the Python
type checker's docs list "call hierarchy". Each is a long-running process with its own project loading; none is a bulk indexer.

**Definitions-only index (universal-ctags).** GPL-2.0, latest release 2026-11-22; definitions only, no call sites or
references; its language list is UNVERIFIED. If ever used it is an external program the owner installs, never bundled
or linked.

**Python's own parser.** The standard library's `ast` module parses Python and nothing else (confirmed from CPython's
documentation source); no standard-library facility parses the other languages.

## C.3 The options, with arithmetic and what breaks first

The budget in numbers: 1,000,000 lines is on the order of 20,000 to 30,000 files (the large public project above has
27,754); a cold build of 5 minutes is 300 s, which is about 10 ms per file for everything (reading git's objects,
parsing, extraction, writing). Today's measured cold build of that project is 14.7 s, about 0.5 ms per file. So a syntax
tier has about 20 times today's cost to spend before the cold target is missed; whether a parsing library fits is a number
nobody has measured here (its README gives none): SPIKE S1 below measures it.

1. **Deepen the hand rules per language.** No dependency, runs on Python 3.9, same speed class as today. Gets: more
   definitions and, with effort, call-like patterns (`name(`) by regular expression. What breaks first: nested and generic
   syntax, multi-line calls, comments and strings holding code, languages with macros or templates; every language's
   rules need an expert and each fix is another special case; calls resolved only by name with no scoping, so the share of
   `may` edges is high and nothing says how high. Verdict: right for what is already done (definitions, imports); a
   poor base for call sites.
2. **A general parsing library with a grammar per language.** Exact syntax for definitions, references and call sites by
   NAME, in about the speed class of C, per file, cacheable by content like today's records. Costs: an outside
   dependency (C extension wheels, per-platform), an interpreter newer than the floor for the current binding (3.11+; some
   grammars 3.10+), one separate package per language (versions to pin and audit), Vue not covered, and NO MEANING: a call
   to `get()` is found by name, not resolved to which `get`. What breaks first: dynamic dispatch, inheritance,
   overloads, implicits: the `may` share on call edges.
3. **The compilers' and language servers' own indexes (SCIP indexers, SemanticDB, a server per language).** Exact meaning:
   calls resolved by type, inherited members, implicits. Costs: each needs the project's own toolchain and a successful
   build (a JDK 17+ for Java: older Java listed unsupported; a built tree and generated headers for C and C++; a
   type-checked TypeScript project), memory (about 2 GB per core for the C and C++ indexer; Node out-of-memory warnings
   on large repos), time (a full compile of a large project is minutes to hours: it cannot run per commit on a laptop), and it
   EXECUTES THE PROJECT'S OWN BUILD, which the map never does today: it can only run in the same sandbox as the grade, never
   in a plain `map build`. No indexer found for Swift. What breaks first: the first project whose build does not run on the
   machine, and staleness between runs.
4. **A hybrid, staged.** Floor: today's hand rules (always, on any machine). Syntax tier: Python by the standard library
   (free), the other languages through an OPTIONAL reader pack (option 2, out of process). Meaning tier: indexes from option 3,
   imported where the project's own toolchain produced them, per language, on a schedule or on request. Every edge in the map
   carries where it came from.

**Decision (by part R's rule: the simplest option that meets the numbers; the others need a stated failure of the simple one).**
Option 1 alone does not meet "who calls what" with an honest `may` share. Option 3 alone fails the laptop and the
per-commit constraints and runs project builds. Option 2 alone may meet every number EXCEPT meaning. So the design is
option 4 STAGED, NOT ALL AT ONCE: (i) Python calls by name from the standard library, no dependency; (ii) the syntax
reader pack for the other languages, only for languages where spike S1 shows it meets the time and memory budget and
spike S2 shows it finds more call sites than the hand rules; (iii) the meaning tier ONLY where spike S3 shows that by-name
resolution leaves a `may` share large enough to matter (the threshold is the owner's: a starting guess is "more than
one call site in five resolves to two or more candidates") AND the project's toolchain is installed. If S3 shows the
`may` share is small, option 3 is not built: that is the failure the simple option must show before the complex one
is paid for. I expected option 4 before writing this; the staging and the spikes are what the argument adds.

## C.4 How an edge is stored, and how it is used (C-calls)

An EDGE is `{from: symbol or file:line, to: a symbol, or the list of candidate symbols, kind: call | reference |
inherit, certainty: exact | by-name | may, source: rules | syntax:<tool, version> | index:<tool, version, commit>}`.
`exact` comes only from a compiler-based index at the commit it names; `by-name` means one definition of that name is
in scope by the syntax; `may` means two or more candidates (all listed). The map keeps the source and the commit of every
edge so that nothing says more than was measured, and a page or a prompt shows "by-name" or "may" in plain words.
`factory map callers <symbol>` and `callees` print them; `map reach` and the affected-tests rule use call edges:
the tests that call a changed function, directly or through up to N hops, are added to the tests the import edges
already give; a `may` edge only ADDS tests, never removes one, so the rule can only become safer than today; an
`exact` edge may narrow only where a project opts in. Edges from an index older than the commit are marked stale (like
analysis paragraphs in W22: by content hash of the files they describe).

## C.5 Jobs as first-class things in the map (C-jobs)

A JOB is `{id, framework or "plain", entry (a main class, a script, a DAG or workflow file), what starts it, reads, writes,
and for each read and write: the resource (table, topic, path), the line, and HOW IT WAS FOUND}`. How, in order of
strength, each marked in the map: (1) a literal in the call (a rule from a framework pack, W23-L7); (2) a constant resolved by
an exact index (the name is held in a constant or a configuration key the index follows); (3) lineage metadata the project
already emits (files in a lineage format the project produces; WHICH FORMATS ARE USED BY WHICH FRAMEWORKS IS UNVERIFIED and is
the first task of C7's research, never assumed); (4) a labelled description by the analysis role (W22), where the name is built
at run time, shown as "may read something the reader cannot name here (line)", never as a fact. WHAT STARTS A JOB is read
from files the kit already reads (workflow files with a schedule, a scheduler's definition file, a stream consumer's
entry class) by rules in a pack. Any job the system holds, not only Spark: plain Scala and Python jobs by their entry
(a main, a script) and their literal reads and writes, scheduled pipelines by the files that schedule them, stream
consumers by the topics they name.

## C.6 Tasks

Every task: a test through the real entry, a removal proof, "demo ok", a pass from a reviewer who is not its builder; each
says what it took out of the core. New package `scripts/deepread/` for the optional reader pack and the index importers
(estimate 1,000 to 1,500 lines, ceiling for the owner); the core's changes are the edge schema in the map's records and the
use in reach and the affected-tests rule (hooks).

- **W23-C1 (the edge model and its use).** The edge record above in the map's file records; `map callers` and `map callees`;
  the affected-tests rule adds tests through call edges (only adds); a stale edge is marked. Tests on a generated
  project with known calls (a direct call, a call through an alias, two definitions of one name: a `may` pair): the right
  edges, the right certainty; the affected tests include the caller's test and never lose one the import edges gave; the
  same commit gives the same bytes. Removal proofs. Core: about 25 lines (schema, the rule); the rest in the map package.
- **W23-C2 (Python calls by name, no dependency).** The standard library's parser already used for Python records call
  sites by name with their lines; a call that matches one definition in scope is `by-name`, two or more `may`. Tested against
  the public project already used for Python (the share of call sites by certainty, and the callers of ten chosen functions
  against a plain text search, by hand: same method as the import check in LARGE-PROJECTS). Removal proof. Core: none
  (the reader package).
- **W23-C3 (the syntax reader pack, optional, out of process).** A pack part (as L7's) that names a reader command, its
  interpreter, the languages it covers and a pinned version of its grammars; the kit runs it in a subprocess on a changed-file
  batch and reads JSON lines back (definitions with lines, call sites by name, references by name, imports); it NEVER
  imports it; a missing interpreter, a crash, a timeout or a memory limit falls back to the hand rules for that file
  and says so in the map. The reference pack is built on the parsing library and the PER-LANGUAGE grammar packages, pinned
  (not the bundle, whose parsers are fetched at run time); the interpreter is the pack's OWN (an interpreter newer than the kit's floor, as the binding's
  own page requires, in a virtual environment that the pack names and `doctor` checks), never the kit's; the core stays on 3.9. THE SUPPLY RULE
  (accepted): anything the deep-reading pack downloads (native parsers, indexers) is fetched ONLY AT SET-UP, pinned to a
  version and a checksum that the pack states, shown to the owner before it is fetched; at run time the kit FAILS CLOSED: a
  parser or indexer that is missing or does not match its checksum is not fetched again and not used, and the map falls back
  to the rules and says so. A test with a stub fetcher: a checksum mismatch at run time uses nothing and says so; no fetch is
  attempted at run time. Removal proof. Covered first: the languages S1 and S2 approve; Vue (parses, no symbols) and
  Swift are listed as not covered with the reason. Tests with a STUB reader command (no outside dependency in the test): the
  contract (JSON lines), the fallback on crash, on timeout, on a partial answer, and that a file read by the pack says so;
  a language the pack does not list is still read by the rules. Removal proof: ignore the fallback and a crashing stub breaks
  the build. Real run only: the reference pack on the three public projects (Spark for Scala, Superset for TypeScript and
  Python, Spring Boot for Java and Kotlin).
- **W23-C4 (the meaning tier: import an index the project's toolchain made).** `factory index import <file>` reads a SCIP
  index (a stream: the format is a Protobuf message, read by a small hand decoder in the standard library from the published
  schema, with a size limit and a streaming read, since an index of a large project can be large: its size is UNVERIFIED) and
  stores `exact` edges and definitions at the commit the index names, mapped to the map's symbols; an index of another
  commit or from an unknown tool version is refused with the reason. `factory index run <language>` runs the indexer
  the pack names ONLY inside the sandbox (the grade's, in a container in real mode), because it builds the project; it
  never runs in `map build`; the result is a file, then imported as above. Tests: a small hand-made index file with known
  occurrences gives the right edges; an index of the wrong commit is refused; a truncated file is refused, not half read;
  the decoder is held against the published schema's test vectors where the schema's repository has them (UNVERIFIED,
  first thing to check). Removal proofs. Not built: running an indexer outside the sandbox; any index the kit cannot tie to a commit.
- **W23-C5 (Scala's gaps).** Where SemanticDB is produced (the project's sbt build with the plugin enabled: the setting is
  verified, the Maven and Gradle ways and Scala 3 are not), the importer reads the `.semanticdb` files (also Protobuf) and
  records occurrences resolved by the compiler: calls resolved by type, inherited members and implicit conversions AS THE
  COMPILER RECORDED THEM. WHETHER MACRO-EXPANDED CODE AND SYNTHETIC IMPLICIT ARGUMENTS ARE RECORDED IS UNVERIFIED; the
  design claims only what the measured run on the public Scala project shows, and the named gaps stay in the interface
  document until a measurement closes each. Tests as C4. Real run only: callers of a central function (Spark's
  `Utils.scala`, used in the earlier measurement) against the plain search and against the by-name edges: how many exact
  edges the compiler adds, how many `may` pairs it resolves.
- **W23-C6 (honest use in `map reach` and the affected tests).** `map reach` states the source of every edge it counts
  ("1,007 importing files; 312 call sites: 240 by name, 58 may, 14 exact"); the affected-tests rule's use of
  `may` and `exact` edges is the one in C.4; a project that has no edges from a tier says so, not zero. Tests through the real
  command on the generated project: the sentence with the counts; no edge of a tier that was not read. Removal proof.
- **W23-C7 (jobs in the map).** The job record of C.5, found by pack rules (W23-L7's patterns, extended to plain jobs: an
  entry and its literal reads and writes; and scheduled starts from the workflow and scheduler files the kit reads), shown in
  `map show <area>` and in the agent's slice and the brief as measured text, with line and how found. First step of the task,
  before any code: research which lineage formats the project's frameworks emit and which are read by which tools (every
  claim verified or marked). Tests on generated jobs (a Spark-style job with literal paths, one with a constant, one with a
  built name): the right reads and writes, the right "how found", and the built name listed as "cannot name here". Removal
  proofs. Core: none beyond the slice's few lines. Not built: running a job; lineage by execution.
- **W23-C8 (cost, and what the kit does when a tier is over budget).** Each tier runs under a time box and a memory limit
  taken from C.1 and says what it did: a tier that exceeds its box on a project stops, keeps what it finished, and the map says
  "syntax tier: 18,200 of 27,754 files, stopped at the time box"; the hand rules are always the floor. A cold and an update
  build are measured on the public projects used before (Spark, Superset, Spring Boot) with each tier on and off, in the
  same table as today's numbers, so a regression in the core's own build is visible. Tests with a stub that is slow and one
  that is large: the time box and the limit hold and are said. Removal proofs.
- **W23-C9 (the spikes that decide, run first).** S1: the reference syntax reader's time and memory per file on the three
  public projects, per language, against the 10 ms per file budget and the 2 GB limit; S2: for each language, call sites
  found by the pack against the hand rules and against a plain search, by hand on ten functions per language; S3: on the
  public Scala project and the Java one, the share of call sites by name that resolve to two or more candidates (the
  `may` share): the number that decides whether C4 and C5 are worth building. Each spike is a card (part R's R6), its
  numbers "measured here". C3 is not built for a language whose S1 or S2 fails, C4 and C5 are not built if S3 is small.
- **W23-C10 (the real run, and what is left out).** A recorded run on the public projects above and one private project, with
  the table of tiers, times, memory, the share of edges by certainty, and the by-hand checks of C2, C3, C5 and C7. The design is
  not called good before it.

## C.7 The steelman against part C

- **"Index the world" is a trap.** Every language added is a dependency, a version to pin and a failure mode: so each tier is
  optional, out of process, time-boxed and falls back to what exists; and the staging builds nothing until a spike shows
  the need.
- **False precision.** A call edge looks exact when it is by name. So every edge carries its certainty and its source,
  and `may` is common and said.
- **Executing builds.** An indexer builds the project, which the map never does. So it only runs in the grade's sandbox and
  never in `map build`; in practice mode (no container) it is refused with the reason.
- **Staleness.** An index is a commit's picture. So it is tied to its commit, and an edge older than the commit is marked stale.
- **A parser in a core with no dependencies.** The reader pack is a subprocess with its own interpreter; the core stays
  free and still on Python 3.9 (the current binding of the parsing library needs 3.11, which is why the pack is a process).
- **Licence.** The tools named are MIT, Apache-2.0 or BSD-3-Clause; the definitions-only index is GPL-2.0 and, if ever used,
  only as an external program the owner installs.
- **Facts that could not be checked.** Several (the bundle's loading, Scala in the Java indexer, Maven and Gradle for
  SemanticDB, macro coverage, the PHP indexer's release, lineage formats) are marked UNVERIFIED and are first steps of the
  tasks, not assumptions.

## C.7b The verified limits, stated plainly as limits

- The parsing library's current release needs a newer Python than the kit's floor: the deep readers run in an interpreter of
  their own that the pack names and `doctor` checks, never in the kit's.
- The Java and Scala indexer supports only current Java versions (17, 21, 25): an older project gets exact structure but not
  exact meaning, and the map says which.
- Swift has no maintained indexer; Vue parses but gives no symbols.
- Downloaded native code is a supply risk: the supply rule above.

## C.8 What part C leaves out, and says so

- A compiler of our own, or a type checker per language.
- Running a project's code or a job to see what it reads and writes; lineage by execution.
- Swift's meaning tier (no indexer found) and Vue's symbols (the bundle has no symbol query for it): both are listed as not covered.
- Any tier that cannot be tied to a commit; any dependency in the core; paid services.
- Macros, implicits and inherited members for any language until a measurement on a real project shows what a tool records.

## History of this page (told once; the body above is the design)

- **2026-11-27, first written.** The library picture (L1 to L9), the research and design stage (R1 to R9), the expert
  challenge (R9), prior art and a steelman against the stage; then part C, deep reading (C1 to C10), with every outside tool it
  names checked by an agent against the tool's own pages (what could not be checked is marked UNVERIFIED).
- **2026-11-27, the attack by reviewer 2.** Ten points: web text reaching builders' prompts through a convention; model text
  moving state through R9, R5 and R4; a "verified" citation cheap to manufacture; "simplest" a judgement dressed as a check; weights
  lowered by splitting and by silence; an agent avoiding the question; one question holding a whole plan; the spike
  measuring the wrong thing; decisions rotting silently; keyword refusals as a target to game. Plus the import-to-package
  mapping, the TOML reader and prior-art corrections. These became decisions 1 to 10 above.
- **2026-11-27, the coordinator's rulings.** Injection accepted in full; model findings ride the existing review rounds and
  are not a new path; citations tied to a registry entry; weights per requirement; the JVM classpath first; prior art narrowed;
  the two slices (the library review stays in slice one, the spike is slice two); and the form: one rule per point.
- **2026-11-27, part C's tool claims re-read by reviewer 2.** Confirmed: the parsing library's current binding needs a newer
  Python than the floor; the Java indexer lists only current Java versions; no maintained Swift indexer. Corrected: Vue is in the
  grammar bundle but has no symbol query. Found: the bundle fetches parsers on first use, so the supply rule was added
  (fetched only at set-up, pinned and checksummed, fail closed at run time).
