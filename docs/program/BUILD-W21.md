# Wave 21: a mature team's existing project

This is a plan, as of 26 November 2026, for wave 21 of Kilburn's own build; status: built in the fourth landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

## Why

This wave is for a kind of existing project the kit could not serve: one that several teams already work on, in
more than one language, at least one of them compiled with a build tool of its own (the wave builds the JVM
languages first), where work arrives as functional specifications written in the language of the business, with no
file names. The factory's primary agent has to
turn such a document into tasks, and each task needs a technical spec that fits the code that is already there.
Such a team also starts some servers before its tests can run, in ways only that team knows.

Three studies looked at the kit against that kind of project: a reading of the code line by line, a reading of what
other tools publish, and a run of the kit on a generated project of that shape. What they found is this wave. The
standard for it: a team that tries the kit on such a project should come away its supporter, so every gap below is
closed or said plainly as not closed.

## What the studies found

| Question | Today | Gap |
|---|---|---|
| Can it read the code? | Python by its own parser; JavaScript, TypeScript, Java and Kotlin by rules. | Scala is counted and never read: no names, no imports, no tests found. The slice an agent gets for a Scala task is empty. Build files of sbt make no areas. |
| Can it run the tests? | Four profiles: two for Python, two for TypeScript. | None for sbt, Maven or Gradle. Their output matches no pattern, so every such test "did not run". The rule that a test may not import the code it judges is silently off for JVM files. Set-up cannot prove a gate for them. Their settings are stripped from the test's surroundings. |
| One project, several build tools | One test command. | A project with three build tools needs a hand-made script. Every change runs every landed acceptance test, which grows without end. |
| Functional spec to tasks | Skills tell the primary to write the requirement, the product document and waves of tasks. The plan check refuses paths that do not exist and tasks too large to read. | Nothing connects a business term to a place in the code. A functional spec has no home. A wave names one area. One fault in a plan stops every card. |
| A technical spec that fits the code | A contract in free text, a list of paths, tests that fail first. The spec writer gets a slice of the map. | No place for design: what exists and will change, what is added, what it follows. Nothing checks that a name a spec cites exists. The spec's checker is given no map. |
| Staying in step as code changes | The map is computed again at each use. | Nothing notices that the code under a spec changed after the spec was written. |
| A new project learning from its own code | The map is used only on an adopted project. | On a new project it never switches on, however much code it builds. |
| What the planner remembers | Notes, lessons and what was tried reach the agents that write specs and code. | None of it reaches the planner. Nothing is kept per area. |
| Control and scale | A fixed number of agents at once, limits by memory, time and attempts, waiting on a subscription's limit. | The number never rises with the queue or falls when a limit is hit. No spend limit. Memory is read as the computer's total, not what is free. |
| The team's own ways | The kit's skills, and one command to start services around the gate. | No way to add the project's own skills, its own ways of starting servers, or its own test runner without changing the kit. |
| People working beside the factory | Observing mode hands approved work to the team's own process. | A card is not compared with pull requests that people have open. |

## Rulings

Each ruling is given with the strongest case against it, because a design that is only argued for has not been
tested.

1. **The core is what decides, and nothing else.** The core holds the runner, the merge job, the flow, the gates,
   the hook, approvals, release, the sandbox and the page. Set-up, install and the set-up interview are a feature
   used once in a project's life: they move beside the core, as adoption did. The readers of languages become a
   package of their own, apart from the map that is made from what they read. *Against:* this is the third time
   the core was "full" and something moved; a limit that moves when pressed is no limit. *For:* a limit on what
   must be audited is worth more when what is inside it is only what decides. So CONTRIBUTING says once which
   modules are the core and why, the core's ceiling falls to what it holds after the move, and the moves are
   renames with no behaviour changed.
2. **A language is read by rules, with no build and no outside tool, and says "cannot tell" where it is unsure.**
   *Against:* a compiler knows the truth; rules guess. A team with Scala will have a compiler's index and the
   kit will be wrong where that index is right. *For:* the plan check runs on every plan and every card; it cannot
   wait for a build of a large project or need a JVM. In the build's own measurements TypeScript read by rules
   resolved nine imports in ten, with none wrong in the files checked by hand. So Scala is read by rules now, measured on a
   large public Scala project before it lands, and reading a compiler's index where a project has one is written
   down as the next step, not built.
3. **A test runner is a row of data, not code.** A profile says which files are tests, the command, what its
   output looks like when tests ran, did not run or failed, and how a test file names what it imports. Profiles
   ship with the kit as files; a project may add its own. The code that decides from a profile stays in the core.
   A test file that no profile understands is refused, never read as if it were a shell script. *Against:* data
   that decides is code by another name, and a project's own profile could say "everything ran". *For:* a profile
   is read from main only and lands only through a change the owner approves, like the settings; and it is
   proven every time it lands or changes, not once at set-up: the kit plants a fault in the project's code and
   the profile must report the failure, or the change that brings the profile does not land.
4. **In a compiled language, "fails first" needs a stub.** A test that names a class which does not exist does
   not fail: it does not compile, and that is "did not run". The spec lands the smallest stub that lets the test
   compile and fail by running; the manifest lists it; the build must replace it. *Against:* a stub is production
   code written by the spec's writer, which the kit forbids. *For:* without it the first rule of the kit cannot
   hold for half of this project. So a stub may hold signatures and one statement that fails, nothing else, and
   the kit checks that.
5. **A project has as many gates as it has build tools.** Each gate names the paths it guards. A change runs the
   gates its files touch and the gates of what imports them; everything runs on a schedule and before a release. The
   schedule
   is kept by a pass the kit already makes (the checks machine's loop, or the runner's where there is no
   machine), never by a timer on a hosting service; a full run that is overdue is said on the page, and a release
   waits for one.
   Landed acceptance tests follow the same rule when the owner chooses it. *Against:* "every landed test on every
   change" is the strongest promise the kit makes, and this weakens it. *For:* on a project whose full run takes
   an hour the strong promise means ten changes a day at most, and the team will switch the kit off. So the
   default stays "all"; "affected" is a setting read from main, said in plain words on the page, and the full run
   before a release cannot be switched off.
6. **A functional spec is kept whole, and every requirement in it is traced to the code or said to be new.** The
   document is stored as given. A script gives each requirement its id. Before tasks are cut, each requirement
   gets a trace: the areas and files it touches, each with a line quoted from the code, or the words "nothing
   exists for this yet". The plan check verifies every quoted line and refuses a task whose files lie outside its
   requirement's trace without a reason. *Against:* matching business words to code is judgement; a mechanical
   check will pass a wrong trace that quotes real lines. *For:* the check does not prove the trace right, it
   proves it is not invented, and it puts the evidence in front of the plan's checker and the owner. The
   hallucinated file is the common failure, and that one it stops.
7. **A technical spec says what it touches, and the kit checks the names.** The contract gains a short design
   part: what exists and will change, what is added, which existing code it follows as its example, what data
   changes shape, where its tests live. Every name under "changes" and "follows" must be in the map at the commit
   the spec was written against. Where the language is not read, the kit says "cannot tell" to the reviewer and
   refuses nothing. *Against:* more sections make longer specs, and length is where agents drift. *For:* each
   section is a list of names with a limit of lines, not prose.
8. **Whether a spec is stale is computed, never stored.** The commit a spec landed at is in git. If a file the
   spec changes was changed since, the builder and the reviewer are told which commits; if a name the spec cites
   is gone, the card goes back to the spec step, alone. *Against:* most changes to a file do not matter to a
   spec, and a card that keeps going back never lands. *For:* which is why a changed file is a note and only a
   vanished name sends a card back.
9. **The team's own knowledge is a pack: files on main that the owner approved.** A pack holds the project's own
   skills, its servers, its profiles, its conventions per area and its glossary. It lands through a change of
   its own kind, never inside a task. Two kinds of thing are in it, held differently. Its text (skills,
   conventions, glossary) reaches an agent marked as the project's own rules: it may add to what the kit asks and
   can lift nothing, because no gate reads text. Its profiles and its servers are different: the kit acts on
   them, so each is proven when it lands or changes (a profile by a planted fault, ruling 3; a server by starting
   it, ruling 10), and every command in them is shown to the owner in full before approval. The kit ships packs
   for common cases and a command to add one. *Against:* a pack is instructions from a file, the exact shape of an
   injection attack.
   *For:* so is the kit's own skill text. What matters is who can change it: only the owner's approval, and it is
   scanned, bounded in size, and shown to the owner in plain words before it lands.
10. **Servers are started by the kit from a named recipe, not by an agent that knows how.** A server has a name,
    a start, a check that it is ready, a stop and a time limit. A skill or a gate names the servers it needs.
    The runner and the merge job start and stop them. *Against:* every team's servers are different, and a recipe
    that almost works is worse than a person who knows. *For:* the recipe is the team's own command, proven at
    set-up by starting it once; an agent left to start servers itself is how a build machine ends up with twenty
    of them running.
11. **The number of agents follows the work, inside limits the owner sets.** Between a least and a most, the
    runner starts more when cards wait, memory is free and no subscription limit was hit lately, and fewer when
    one was. Finishing comes first: no new build starts while reviews wait beyond a count. Two builds never
    change the same files at once. Memory is counted as what is free now, not what the computer has. *Against:*
    published accounts say many agents at once cost far more for
    little, and conflict when they write. *For:* which is why the rule is to finish before starting, to keep
    writers apart, and to start low. A day's use has a limit too, in the units the kit can see: the
    tokens a tool reports and the minutes agents ran. It cannot see what a subscription charges, and says so.
12. **A new project is read as soon as it has code.** *Against:* while a project is small the map says little,
    and its "cannot tell" and its refusals could stop plans the owner would accept, costing more than they save.
    *For:* the refusals that matter on a small project are the same two: a path that is not there and a task too
    large to read, and neither fires on a project of a few files unless the plan is wrong. What the map gives
    early is what the owner asked for: each later spec is written against what the earlier ones built.

## Tasks

Every task: a test through the real entry (the command line, the runner's tick, the merge job's grade, the page),
a removal proof, "demo ok", and a pass from a reviewer who is not its builder. A task that adds to the core says
what it took out.

### Structure (builder 2; first, the others need the room)

- **W21-S1.** Set-up, install and the interview move beside the core. Renames only.
- **W21-S2.** The language readers become their own package beside the map. Renames only. Ceilings for both, by
  the one test that holds ceilings.
- **W21-S3.** CONTRIBUTING says which modules are the core and why. The core's ceiling stays what main states
  for the length of this wave and falls once, at its landing, to what the core then holds: an earlier line here
  set it from an estimate, and the estimate was wrong within the hour.

### Reading the code (builder 11, builder 12)

- **W21-L1 (11).** Scala is read: packages, classes, traits, objects, top-level definitions; imports with
  selectors, wildcards, renames, relative imports and package objects; resolved by package and name; "cannot tell"
  below the share already used for other languages.
- **W21-L2 (11).** Build files of sbt make areas, with its sub-projects. Tests are found by where they live and
  how they are named and by what they import, for the usual Scala test libraries. Worksheets, build scripts,
  query files and notebooks are each classed as what they are, and a notebook's code cells are counted as code.
- **W21-L3 (11).** `factory map find <words>`: where a term appears in names, paths and text, ranked, bounded,
  each hit with its line. Deterministic: the same commit gives the same answer.
- **W21-L4 (12).** A file that is counted but not read still appears in an agent's slice, with its size and its
  test. The slice for a task in an unread language is never empty.
- **W21-L5 (coordinator).** The Scala reader is measured on a large public Scala project and the TypeScript
  reader on a large public React project: sixty files each checked by hand, the share resolved, time and memory.

### Running the tests (builders 7, 10, 3, 6)

- **W21-G1 (7).** Profiles are files. The four that exist move out of the code. Profiles for sbt, Maven and
  Gradle: which files are tests, the command for one test and for all, the lines that mean ran, did not run,
  failed, did not compile. Each held by recorded real output of the tool. A profile that lands or changes, in
  the kit or in a project's pack, is proven by a planted fault before it may land (with W21-G4 and W21-P3).
- **W21-G2 (7).** The rule that an acceptance test may not import the code it judges holds for JVM languages, by
  the profile's own import form. A test file no profile understands is refused.
- **W21-G3 (7).** The stub rule for compiled languages (ruling 4).
- **W21-G4 (10).** Set-up proves a gate for a JVM project by planting a fault, and refuses to call a mixed
  project proven when only one of its languages was.
- **W21-G5 (3).** The test's surroundings: a named list of settings the project's build tool needs is let
  through; the build tools' caches are kept between runs and reach the sandbox; what real mode's closed network
  means for fetching packages is said, with the setting that opens the project's own package hosts.
- **W21-G6 (3).** Several gates, each with its paths, its profile, its command and its time limit (ruling 5).
- **W21-G7 (6).** Which landed acceptance tests run on a change: all, or those affected, with the full run on a
  schedule and before a release. One setting says how often the full run is due, for gates and acceptance tests
  alike; the kit's own pass keeps it; an overdue run is the page's item and holds a release.
- **W21-G8 (10).** The limit on new packages reads the JVM build files.

### From a functional spec to a technical spec (builders 9, 14, 12, 2)

- **W21-T1 (9).** A functional spec has a home: kept as given, ids made by a script, a changed document marks
  the requirements that changed and the kit's change path follows them to tasks.
- **W21-T2 (14).** The trace and the glossary (ruling 6): the file, the plan-check rule, the skill text, and the
  owner's view of it in plain words.
- **W21-T3 (9).** The contract's design part and its check for form and length (ruling 7).
- **W21-T4 (12).** Every name a spec cites under "changes" and "follows" is checked against the map when the
  spec is graded; the spec's checker is given the slice.
- **W21-T5 (12).** Staleness, computed (ruling 8).
- **W21-T6 (2).** A wave may name several areas. A fault in one task of a plan holds that task, not every card.
- **W21-T7 (14).** `factory plan brief`: what the planner should read before cutting tasks, in one bounded text:
  the map's top level, the areas the trace names, the notes, lessons and conventions for them, the glossary.

### A new project (builder 12)

- **W21-N1.** The map is on when main holds code. Later waves are held against what earlier waves built.

### The project's own pack (builders 5, 13, 8)

- **W21-P1 (5).** The project's own skills: files on main with the roles and the paths they apply to, loaded
  only when a task touches those paths, bounded, placed in the prompt as the project's own rules.
- **W21-P2 (13).** Servers by name (ruling 10; called servers because the kit's "services" are the outside ones
  that hold secrets): used by gates and by agents' runs, started and stopped by the
  kit, proven at set-up, never left running; what real mode's container means for them is said.
- **W21-P3 (8).** `factory pack list`, `add`, `check`; the pack change kind that the owner approves, shown in
  plain words; packs shipped with the kit for a JVM project with sbt, one with Maven or Gradle, and a React
  interface.
- **W21-P4 (5).** Conventions per area: short files in the pack, loaded with the slice when that area is
  touched, each naming the code it was taken from; a convention whose example is gone is marked.
- **W21-P5 (5).** A card is compared with the pull requests people have open; an overlap is said on the page and
  to the builder.

### Control and scale (builders 15, 13)

- **W21-A1 (15).** The number of agents (ruling 11): least and most, the queue, limits hit lately, finishing
  before starting, a reserve for reviews. Memory is read as what is free now (today it is the computer's total).
  The page says how many run and why.
- **W21-A2 (13).** A day's limit of use per model family, in tokens a tool reports and in minutes run (a tool
  that reports no tokens is held by minutes); reaching it pauses builds and is the page's item.
- **W21-A3 (15).** A run that died with the machine is not an attempt.

### Documents (writers A, B, C; reviewer 4)

- **W21-D1 (C).** A guide for a team bringing an existing project: what the kit reads, what it does not, the
  first week, how to write a pack.
- **W21-D2 (A, B).** The README, the long form, the product document and the pages for settings, commands,
  formats and architecture follow each task as it passes.
- **W21-D3 (C).** The comparison page is read again against what the other tools publish about each of these
  points.

### Proof (coordinator)

- **W21-X1.** The simulated run on a generated project of this shape is repeated after the wave; every fault it
  found the first time is gone or is on the list below.
- **W21-X2.** Go-ahead rounds gain a fourth case: three testers on a mature project with a JVM build, Python and
  a web interface, given a functional spec.

## Rulings made while the wave was being built

- **Where new code goes when the core is near its ceiling.** The count of what the wave adds to the core was first
  too low a second time (the ledger has it). Ruling 1 is applied literally: code that reads, formats or helps someone
  write, and decides nothing about what may land, goes in a package beside the core with a ceiling of its own. A
  ceiling main states never rises on the branch; a package main does not have yet states its own number at its first
  landing. So: the Scala reader, the notebook reader, the reading of test names and of JVM build files go to
  `scripts/readers/` (ceiling 1,600); the Scala resolver stays in the map (ceiling back to main's 2,700, not above);
  `map find` and the paged lists go to `scripts/mapquery/` (asking a built map is not building it; 600); the making of
  requirement ids goes to `scripts/planning/` (400), the plan check's guard stays in the core; the team pack's reader
  is `scripts/teampack/` (1,000); what only reports (the wave report, the summary, the self report, the monitor, the
  heartbeat, the health page) becomes `scripts/reporting/` if nothing in it decides (W21-S4, builder 2). The day's
  limit of use stays in the core: it decides whether a run may start. Case against: six packages are more places to
  look, and a split can be a way to dodge a count. Answer: each split is along a line a reader can say in one sentence
  (reading, asking, helping to write, reporting, deciding), each package is counted and ceilinged by the same test,
  and the core's ceiling falls at the landing to what the core holds.
- **Which landed tests a change must run (W21-G7).** The reach of a change is never trusted alone. A changed file
  outside every landed task's paths runs everything, except documentation; build, manifest, lock and dependency
  files, test infrastructure, settings and the kit's own files always run everything; so does a delete or a rename.
  The full run, at most once a day, does not stand in for this.
- **A planted fault must compile (W21-G4).** In a compiled language a fault that breaks the build proves nothing: the
  proof tells "did not build" from "a test failed", and only the second counts as caught.
- **A server that does not start is the recipe's fault (W21-P2).** It is never counted as an attempt of the card, and
  the owner is told which server, its last lines, and which pack holds the recipe.
- **The pack part is `servers`.** "Services" already means the outside services with secrets.
- **A pack may close paths (W21-T8).** `closed.json` in a pack lists paths with a reason in plain words; a plan may
  not name one, and a change may not touch one without a plan. It is text that lifts nothing.

- **Reading stays beside the core; what returns a refusal is core.** Asked when the rule that a compiled test may
  not load the code it judges was moved out to make room. Taking imports, package clauses and code lines out of a
  file is reading (text in, facts out, no verdict) and sits with the readers; the function that says "refused,
  because" is called by the merge job to refuse a spec or a build and is core, however small.
- **The page as computed is core; the page as drawn is not.** The queue and the owner's records are checked against
  what the page computes (which cards wait, which versions are offered), so that stays. Drawing it as text and as a
  web page decides nothing and moved beside the core as one unit, with a test that no deciding module imports it.
  Case against: rule 5 forbids moving code out a function at a time to dodge a count. Answer: it is one side of a
  seam a reader can say in a sentence, moved whole, and a wrong drawing fails to the safe side because the owner's
  press is checked against the computed side.
- **A pack's server is proven after the owner approves, at the landing step.** Ruled so; reversed within the hour
  on the reviewer's word that the grade is the same clean place a task's tests run; then the reviewer found it was
  not (the proof started the server outside the tests' container), the builder put it behind the container wrapper,
  and the wrapper could not carry it: three wrapped commands land in three containers, and the servers the shipped
  packs bring are containers themselves. So the first ruling stands: before approval the grade checks the form only
  and the page shows every command in full, saying they have not been run; after approval the server is started,
  waited for and stopped once where a gate's servers from main run, and one that does not come up does not land.
  Case against: the owner approves a recipe nobody has started. Accepted, and said on the page.
- **A pack profile may not loosen the gate.** It may not carry the name of a kit profile, and it sets only how its
  tool runs and reports, never which tests count; set-up writes the acceptance settings so the settings win.
- **A frozen document is never changed by any factory change**, not only by a plan: one guard at the merge job's
  scope check, a rename included.
- **A ceiling main does not state yet is held too.** A new package is held to the first number its decision line had
  on the branch; a higher number needs a second line, "Ceiling raised", kept beside the first with its reason.

- **What decides sits in the core, and the count is taken by a reviewer.** Asked late in the wave, a reviewer found
  about 320 lines beside the core that return a refusal the merge job acts on: the checks and proofs of a pack, and
  the rule check, stamp and approvable item of a settings change. The ledger has the story. Rulings: no more deciding
  code is placed beside the core to fit a number; room is made only by moving out what decides nothing; the lines
  counted are named as owed to the core, and they move back when there is room or when the owner raises the ceiling;
  a test is owed that fails when a package beside the core is what the merge job refuses on. Whether the ceiling
  rises is the owner's decision, asked and not yet answered.
- **A folder is part of a build only when the build says so.** A folder an ancestor build lists as a module is never
  a gate of its own; a folder with a build file that a module-declaring ancestor does not list is a gate of its own,
  same tool or not; under a plain build that declares no modules a nested build of the same tool is "cannot tell":
  one gate, and set-up names the folders in words. No guess by a folder's name.
- **A message never gives advice that does not clear it.** Every sentence of set-up or the health check that names a
  setting or a remedy is followed by a test that does what it says and sees the problem go. Eleven were checked and
  three were wrong.
- **"Did not run" is of two kinds.** A crash, a compile error or a missing class decides first, because their lines
  also look like failures and a test that cannot even be loaded proves nothing. "Nothing ran in this module" decides
  only where no passed or failed line shows anywhere. Checking failed lines first was ruled, tried and withdrawn.
- **A settings change is refused while main has moved a key it moves.** In both ways of approving, not only with
  the owner's records: the approval was given for a change from one value to another, and main no longer holds the
  first.
- **A build's own name for a module is resolved as the build tool resolves it.** A name written with a property is
  read from the properties of the build files of the project; a pattern of known endings was built, measured, and
  sent back, because it joined two modules whose names differ by an ending.

- **The kit never asks a tree a change has run in where its git folder is.** A reviewer showed, and a builder then
  measured on the branch, that a change's own commands (an install script, a test command) run before the kit reads
  the work tree with git, and can steer what git answers: a replace ref made so that only a harmless file seems
  changed (only that file's gate runs, and a change that breaks the project grades green); the tree's pointer to its
  git folder rewritten; a plain reset of the tree (the landing proof then binds another tree); a hook, a monitor or a
  driver set in the shared git folder (code then runs as the kit, at the release's push too); an external diff (the
  reviewer is shown text the change chose). Ruled as one rule, not a list of bad forms: every git the kit starts goes
  through one helper, which ignores replace refs, hooks, the monitor, the pager and the computer-wide settings, signs
  in the one way the documents name, and names a work tree's git folder from the root's own record; main's tests are
  taken before any command of the change runs; after every phase in which such a command ran the job checks that the
  tree is still on the commit it recorded and that what steers git has the fingerprint it had at the job's start, and
  is refused, in words that name what changed, when either differs. A static test holds that no git starts outside
  the helper. Not taken: giving project commands a tree with no git folder at all, because honest builds read git at
  build time. Said, not closed: on a computer with no container a process a change leaves behind runs as the owner.
- **The baseline of a guard is held where the guarded thing cannot write it.** The first form of the fingerprint
  kept its baseline in a file under the project, which a change's command can write as easily as the setting it
  guards. The job holds it in memory; the file only carries a refusal to the next job, and the owner's own command
  clears it. A change the owner makes to their settings between two jobs is not a job's doing and refuses neither.
- **A proof that could not be made is not a proof that was tried.** A planted-fault proof with no file to plant in is
  said as not made, is tried again on the next pass, and is recorded as done only when made or when the wave holds
  nothing that can carry a fault.
- **A report is read as the tool wrote it, less what a terminal adds.** A real runner coloured its report where the
  grade runs it, the patterns missed, and an honest build was refused; the recordings had been made where it did not
  colour. One function strips terminal codes, for the recorder and for the grade, and a recording is made in the
  environment the grade gives the runner.
- **What the page only draws leaves the core; what the command line only routes leaves it too.** With the repairs
  above the core would have passed its ceiling. A reviewer counted, function by function, what in the core decides
  nothing: the page's display sentences and the dispatch of commands. Both move beside the core whole, each with a
  proof that nothing a person or a project's own checks read changes (the drawn page byte for byte; every exit code
  pinned by a test first). The core's own ceiling is not touched.
- **A real project may run on the owner's own computer, by a choice only the owner can record.** The owner asked for
  it as the first way to run. It is one mode with a recorded place, read from main and never from the local file; no
  agent can make or widen it; what real work keeps is unchanged, and what it loses is said at every start.
- **A halt lives where a lost computer cannot lift it.** Read on the branch: a halt was a local file, so a wiped
  folder or a fresh clone lifted it silently, and two runners on two computers could work one project. The halt is a
  mark on the page issue, read before any start and any landing; a second runner refuses while another's heartbeat is
  fresh.
- **The order of landings, as the owner set it on 27 November.** Landing 4 is this wave and the safety repairs made
  while it was built. A FIFTH landing, wave 22 (`docs/program/BUILD-W22.md`), is required before any go-ahead: its
  building starts when landing 4 is frozen. The counted go-ahead rounds (two clean ones in a row) run on what the
  fifth landing holds, because they must test what is published; one round runs after landing 4, uncounted, to find
  faults early. Then the owner's go or not yet, the first public version, and the owner's own practice run from the
  public copy. A SIXTH landing follows on the public repository; its designs are on the branch as
  `docs/program/DESIGN-W23-*.md` and nothing of it is built.
- **What the sixth landing is for, in the owner's words made plain.** A research and design stage inside the existing
  steps (the flow itself does not change): at the plan and at each task's spec, the approach comes from the code
  index where code exists and otherwise from research into papers and open-source libraries, against stated numbers
  for size, memory and severity, with the simplest option that meets the numbers as the default and an expert
  challenge on every spec. Every language read in depth, with who calls what, and every kind of job the system runs
  read for what it reads and writes. One infrastructure role for every provider a project uses, security scanners
  as gates, and compute rented for models under hard ceilings the owner sets.
- **Room in the core was made by moving wording out, not by a second raise, and the cost is recorded.** With the
  safety repairs the core would have passed its ceiling. The owner was asked for a raise and had not answered; nine
  functions that only word things for the page and for set-up were moved beside the core (one that starts a command
  with a secret was ruled to stay). The cost: the repairs waited about an hour for the room. The auditor's objection
  is recorded with it: a raise of the core is the owner's decision, so choosing another way was a choice made for
  the owner; the owner has been told so and asked for the fifth landing's ceiling.
- **The address of a push is never read from the project's own git settings.** Ruled on the third round of the
  review: the address is built from the settings as read from main and compared whole; where a project has no web
  address the kit uses the one it recorded at its first push and refuses when origin differs, naming both.

## From the simulated run

The kit was run on a generated project large enough to meet the map's limits: several hundred commits, three
languages with a build tool of their own, with query files, notebooks, a generated folder, lock files, the team's
own CI and instruction files, and a functional specification of six requirements. A build tool for the JVM part
was not installed; a stand-in printed its output. What it confirmed is above. What it added:

- **W21-O1 (builder 16). A project with a past is never taken for new.** With a few hundred commits in the
  repository, pressing Enter at "new or existing" chose new, and set-up wrote starter code and edited the README.
  Set-up decides from what it sees (commits, code, a build file); it asks only when it cannot tell; it never writes
  starter code into a repository that has code; it lists every file of the project it would touch before it does.
- **W21-O2 (builder 16). Set-up asks the owner only what an owner can answer.** It asked 41 questions on this
  project; about a quarter could be answered by someone who is not an engineer. Each question is answered by the
  kit from what it finds, asked in words an owner can answer, or collected into one short list "for whoever
  administers GitHub for you", shown once at the end. A test counts the questions asked on a project of this kind
  and holds the number.
- **W21-O3 (builder 16). Doctor's words.** Four slips a reader would stumble on, named in the run's report.
- **W21-A4 (builder 15). Two agents at once do not collide in one copy of the repository.** With more than one
  agent running, adding a working copy failed on a lock and another card's fetch failed on a half-made one: a card
  lost its turn three times in three runs. The runner's own git steps on the shared copy are taken one at a time.
- **W21-A5 (builder 15). A subscription's own reset time is used** where the tool states it, instead of trying
  again every half hour.
- **W21-G9 (builder 7). A judging command with quotes does not crash the grade.** A command in the form a JVM
  build tool expects raised an error the kit did not catch.
- **W21-G10 (builder 7). What the spec writer is told about tests comes from the profile.** The prompt named
  Python test files and a Python runner on a task in another language.
- **W21-G11 (builder 7). A wrapper is not a test.** A script in one language that only starts another language's
  build tool was accepted as the acceptance test with no real test on main, and a test that asserts nothing
  passed the build's grade. Reproduce both from the run's files; the judge must be shown a test that failed
  before the build and passes after, in the language of the code it judges or through its profile.
- **W21-L6 (builder 11). The owner's text names what was not read.** It said "mostly" two languages and that
  imports were followed fully, of a project where two thirds of the code was only counted. It says which
  languages were counted and not read, and what share of the code that is. Lists that are cut say so and can be
  paged: an area's table showed 40 of 96 files and the one that mattered was not among them.
- **W21-T8 (builder 14). The plan check knows what a plan may not name.** Accepted in the run: tasks naming a
  generated folder, a generated client and a lock file; a task whose stated size was a twentieth of the file it
  named; a requirement whose trace named four layers served by a task in one. A task may not name generated or
  data files unless it says it regenerates them; a task's stated size is held against the lines it names; each
  area a requirement's trace names is served by a task or the plan says why not; and a project's pack may close
  paths to tasks (a module the team has frozen), which the plan check then refuses with the pack's reason.
- **W21-T9 (builder 12). A landed spec is checked again when its files go.** A spec already on main that names a
  path since deleted was not noticed; with W21-T5.
- What held in the run: the map for Python and TypeScript (exact, fast), the refusals of a path that does not
  exist, a task too large and a requirement no task serves, two cards never building the same file at once,
  "cannot tell" said honestly for the unread language, and nothing of the project's own (its CI file, its code
  owners file, its instruction files) touched.

## From the simulations on the branch, run A

Run on the branch head of 26 Nov by fresh agents of a cheaper model, each acting as an owner: two on a private copy
of a real half-built project (adopting it, then working in it), one on a large public project in Python and
TypeScript. 89 cases tried, 60 worked; 24 findings, 12 confirmed by a second agent who tried to refute each (2
blockers, 9 gaps, 1 nit). The words are the second agent's. Each is a task; the reviewer is its builder's.

- **A-1 (blocker; builder 16). A project's own settings key makes set-up, doctor and install refuse, and the advice
  cannot be followed.** Reran r01 in my copy: set-up refuses ('own_tool is not a setting the kit knows ... Run
  set-up again and correct that answer'), install refuses too, and the kit rolls everything back. The check is
  deliberate typo protection (common.py:692, FAULTS #15), but it exempts only keys starting with '_'. A real
  half-built project already has a key of its own in .factory/config.json that its own script reads and exits on if it
  is missing or renamed, and the config path is hard-coded (common.py:469). The advice is circular because no set-up
  question exists for such a key. A real project in this state cannot adopt the kit.
- **A-2 (gap; builder 18 (one cause with R2-16)). Set-up that fails at the publish step leaves its files in the
  project, with no word of it.** Reproduced. The label check (adopt.safe_label in wizard.py) runs before the
  try/except that calls journal.undo(). A GitHub failure there ends with 'refused: gh api ...' and .factory/, docs/
  and .gitignore left in the working tree, and no 'Nothing was kept' line. docs/COMMANDS.md:170 promises 'A refused
  set-up leaves nothing behind'. A rerun does work, so the harm is limited to the broken promise and the stray
  files.
- **A-3 (gap; builder 16). The plan check requires edits to the project's own master document, and 'frozen
  documents' do not stop it.** Reproduced. plan check refuses until the file at docs/program/PRD.md has the marked
  requirement block, Architecture and Outside services sections, and plan open then puts that file in the plan pull
  request. The master path is fixed (plan.py:20, plan_paths default). The set-up question for frozen_docs says
  'which the factory must never touch' (wizard.py:305-309), but SETTINGS.md:142 says the setting only withholds the
  one-line status pointer. So the question promises more than the code does, and a project with its own document at
  that path cannot keep it untouched.
- **A-4 (gap; builder 18). The as-is record lists things that are not project files as 'documents name files the
  code lacks'.** Reproduced. adopt.documents() (adopt.py:536-572) takes any token with a '/' and an extension-like
  suffix that is not a tracked path. That counts ~/.cache/tool.db, /var/tmp/fixture.json and an image tag such as
  vendor/imagename:1.9.0 (the '.0' passes as an extension). The repro counted 4 findings from 4 non-problems. The
  owner is asked to review these as the project's as-is record, so false 'missing' rows add noise to a document the
  kit presents as accurate.
- **A-5 (nit; builder 18). A failing install step (grade_setup_cmd) is reported as 'the project's own tests fail on
  main'.** Reproduced. A grade_setup_cmd that exits 3 makes adopt print 'The project's own tests fail on main as it
  is' (adopt.py:810 gate_words), and the tests never ran. The tail output is the only hint of the real cause. The
  message is misleading but only mildly harmful.
- **A-6 (gap; builder 16). Issue from the project's issue template silently ignored after set-up chose a different
  label.** Reproduced. The kit's own template (templates/card.md, copied by set-up's plan_init) applies the label
  'factory'. adopt.safe_label switches the flow to 'factory-adopted' when open issues already carry 'factory'.
  Nothing rewrites the template or warns, so an issue filed from the kit's own template gets no card, note or
  comment. A project that used an older factory build and has old issues labelled 'factory' can really be in this
  state. The harm is limited to a silent miss that the owner can fix by editing the template.
- **A-7 (gap; builder 17). Page keeps offering approve/hold for a build the owner already approved while the old
  process lands.** Reproduced through the real walk (step 14, the owner approves on the page, then runner and
  machine passes). The page notes say '1 approved change ready; lands after the cut-over'. The same page still lists
  the same version under waiting with ['approve','hold']. The card blocker reads 'approved on <sha>; owner_approval:
  every needs an owner to approve on the page'. HOW-IT-WORKS says an approved change waits and the page says so, but
  it does not say the page also asks again. The owner cannot tell approved work from work still needing a decision.
- **A-8 (gap; builder 16). Set-up puts the project's own tracked .claude/skills/ folder into .gitignore.**
  Reproduced. IGNORE in scripts/sfk/plan.py includes '.claude/skills/', and set-up writes it into the project's
  .gitignore. FIRST_HOUR.md says that for a project that already has its own instruction file, install puts the
  skills in ~/.claude/skills. For those projects the ignore line therefore protects nothing, and it hides the
  project's own skills folder. A new file there does not show in git status and git add -A does not stage it. Files
  already tracked keep working, so the first sign is a missing file later.
- **A-9 (gap; builder 3). A TypeScript/vitest project is given the python-unittest gate without a word.**
  Reproduced. common.py defaults gate_profile to 'python-unittest'. Set-up and adopt do not detect the language, ask
  for the profile or write it, and doctor does not mention a mismatch. SETTINGS.md itself warns that a wrong profile
  runs the wrong test command, and EXISTING-PROJECTS.md lists TypeScript as a supported gate. A first-time
  TypeScript adopter is therefore silently on the Python gate. The failure later shows as an opaque spec-step error
  instead of the cause. This is a missing detection or warning, not a crash.
- **A-10 (blocker; builder 20 (the same as R2-52)). TypeScript path aliases silently lost when tsconfig.json has
  comments.** Reproduced in my copy: with a comment in tsconfig.json the map has 0 edges and the import is kind
  'external'; the same file without the comment gives 2 edges. resolve.py JavaScript.setup (around line 162) calls
  json.loads on the tsconfig, so a comment raises and the file is skipped silently. Comments in tsconfig.json are
  valid and common. This is reached through ordinary `map build` and `map reach`. Reach and the 'importers' count
  come out much too low with no warning. I did not re-run the full-size figures, so those numbers are the auditor's.
- **A-11 (gap; builder 20). `import pandas` wired to a local folder of the same name; stdlib copy/json called
  unresolved.** Reproduced: app/core.py `import pandas` gets an edge to tests/data/pandas/__init__.py.
  Python.__init__ in resolve.py marks any folder that has an __init__.py as 'trusted' wherever it sits, so it
  matches every importer. `import copy` is recorded 'unresolved' because the project has a copy.py somewhere. This
  is reached through `map build`, and the layout (a nested package with __init__.py under tests/) is common. The map
  is wrong, but only on a few edges and it is not silent corruption of everything. The project's own sibling json.py
  also gets linked from an absolute import, which Python 3 would not do.
- **A-12 (gap; builder 20). A test is paired 'by name' with any file of the same base name across languages and
  packages.** Reproduced: web/test/config.test.ts is listed as the test of server/s/config.py. testmap.cover matches
  on stem alone. mirror() only ranks the candidates, and a score of 0 still matches. There is no language check. The
  design doc (DESIGN-code-map.md) and the module docstring say 'beside or mirroring x', which this does not honour.
  So files with no test show as tested, and the builder is handed a wrong test to run.

Rulings with them. A-1: a project's own keys in the settings file are kept and never read by the kit; set-up finds
them, tells the owner in plain words which they are, and writes their names under one setting (`own_keys`); every
other unknown key is still refused as a likely typing mistake. A-3: the frozen-documents answer means what its
question says: a plan may not change a frozen document, and when the project already has its own document where
the kit's master document would go, set-up puts the kit's elsewhere and records the path. A-8: the kit ignores only
the files it wrote, by name, never a folder the project may own. A-9: set-up reads which test tools the project
uses and writes the matching profile, or says it cannot tell and asks nothing technical: the gate is then proven
by the planted fault or not turned on. A-12: a test is the test of a file only in the same language and beside or
mirroring it; a name alone is "cannot tell".

Only a real run can show (for the real-run list, writer A): whether doctor's "signed in" line is a false ok with
the network down; a project's own timed merge workflow racing the kit's lander during the cut-over; who the host
reports as the merger when an owner merges a build by hand; whether the protection the kit needs can be set on
every paid plan; a project's formatter refusing files the kit writes; an instruction file telling agents to run
a command the kit does not have; the real test runner of a mixed project started from the proof's copy.

## From the simulations on the branch, run B

Run on the branch at 15:55 on 26 Nov by fresh agents of a cheaper model on a generated project of several teams with
three build tools, a functional specification and servers its tests need: one from the specification to tasks and
specs, one on gates and the team's own pack. 107 cases tried, 63 worked; 31 findings, 12 confirmed by a second agent
(3 blockers, 6 gaps, 3 nits). Several were already being fixed when the run reported: the pack ones in the pack's
own review, the two document ones by the writers.

- **B-1 (blocker; builder 14). `factory queue` opens cards from a plan whose trace is stale or missing, although
  `factory plan check` refuses it.** Reproduced in my own copy: plan check on main exits 1 (quoted line gone from
  LateFeeRule.scala) and the queue run still prints 'opened card #1'. Cause in scripts/sfk/queue.py sort_out:
  wave_dir is 'docs/plan', so base is 'docs/plan/' and the trace problem 'docs/plan/trace.json:2: ...' passes the
  startswith(base) test. It then falls into the 'problem of the wave file itself' branch, which holds only tasks
  whose wave is 'trace'. There are none, so nothing is held and nothing goes into `whole`. plan_in_use_problems does
  call plan.check_cfg, so the problem is seen and then dropped. This contradicts plan.py's own message ('The factory
  opens no work from a plan with a problem') and COMMANDS.md. It is reached through the runner's queue tick with an
  ordinary plan.
- **B-2 (nit; writer C). docs/EXISTING-PROJECTS.md says four features are 'Not built yet' that exist and work.** The
  repro runs, exits 1 and prints four 'Not built yet' lines. In the same run `plan ids` and `plan brief` exit 0 and
  work, the trace is checked by plan check, and missing files and Python, TypeScript and Java symbols are refused in
  the spec grade. The docs (COMMANDS.md, FORMATS.md, MODULES.md) describe these as built, so the page contradicts
  the kit's other documents. Only the staleness warning and Scala parts of the spec-checking paragraph are really
  unbuilt.
- **B-3 (nit; builder 9). `factory plan ids` prints 'R-1 new ... R-9 new' and then refuses, writing nothing.** The
  repro runs. It exits 1 with nine 'R-n new' lines before 'refused: docs/program/PRD.md has no requirements
  section', and I confirmed no ids file is written. The command is reached by the planner with a real set-up (a
  project with no PRD). The success-looking lines before the refusal are misleading but harmless. The `plan brief`
  half of the finding was not run, so it is not confirmed.
- **B-4 (blocker; builder 3). A project with sbt, Python and npm cannot pass set-up: the test command it writes
  cannot succeed.** Reproduced on my own copy (c02b exits 1 with 'Your tests fail on your project as it is'; c02
  shows each gate exits 0 alone and the joined test_cmd exits 2 with "can't cd to web"). wizard.py:471 joins each
  gate's already-`cd`ed setup_cmd and cmd with ' && ', so after the first `cd` the next `cd` fails. Entry is
  wizard.run, a real path; docs/EXISTING-PROJECTS.md says set-up finds the gates and asks nothing, so a healthy
  3-tool project is refused with a false reason. 'Set-up proving each gate of a mixed project' is documented as not
  built, but this is a broken command, not a missing proof.
- **B-5 (gap; builder 19). A credential printed by a test is posted unredacted in the commit status description.**
  Reproduced: 'Sup3rS3cretPw' is in the factory/grader status description. mergejob.failure_text puts the first
  FAILING_LINE line, unscanned, into the status, and github.post_status sends description[:140] as is. The card
  comment goes through leaks.safe and is withheld, so the kit scans one channel and not the other. Reached through
  the machine pass. The ghp_ token part of the claim did not reproduce here (it was withheld); the password line did
  leak. A commit status is readable by repository readers.
- **B-6 (blocker; builder 8). Pack servers, profiles and skills are never checked, proven or shown; the owner screen
  says none.** Reproduced: screen shows '2 servers, 1 test runner' / commands 'none' / problems 'nothing', the pack
  lands with owner approval, and pack check says clean. teampack.reader.OWNERS registers only glossary;
  sfk/servers.py has check_servers/describe_server/prove but no pack_check/pack_commands/pack_prove names, so
  nothing is wired. docs/PACKS.md says the page shows every command in full and a server is started and waited for
  before landing. (EXISTING-PROJECTS.md still says packs are 'Not built yet', a stale conflict, but PACKS.md and the
  page itself assert completeness and the page's 'none' is false because pack servers are run by gateprofile.)
- **B-7 (gap; builder 8). pack check is clean for a skill with no sections and a server with no ready command.**
  Reproduced: pack check names only the glossary line and passes skills/one.md and servers/db.json. Same
  unregistered-owner cause as the owner-screen finding; docs/PACKS.md says pack check names each problem.
- **B-8 (gap; builder 5). A pack's skills and conventions reach no agent.** Reproduced: the spec_writer prompt holds
  neither marker. Only glossary is read from packs (brief.py); no code under sfk reads pack skills or conventions.
  docs/PACKS.md says a team writes them 'to have its agents follow' them and calls skills 'how the agents do one
  thing'.
- **B-9 (gap; builder 3). A hand-edit that leaves a gate without cmd crashes the checks machine and the page says
  nothing.** Reproduced: machine_once raises KeyError 'cmd' every pass and the page notes are empty.
  gateprofile.gate_problems runs only from common.config_problems (set-up); mergejob.rule_problems does not call it.
  docs/SETTINGS.md says an unreadable gates entry is refused by name and gates are read from main. A text `gates` is
  handled; an object missing cmd is not.
- **B-10 (nit; builder 3). Invalid gate settings on main are accepted at grade time and silently dropped.**
  Reproduced: a gate with a bad name and unknown key merges, and gate_env with a secret name is silently filtered.
  Same missing validation on main as the crash finding; SETTINGS.md says gate_env secret names are refused and
  unreadable entries refused by name. Low impact.
- **B-11 (gap; builder 3). A gate's own servers list is validated but never started.** Reproduced: with
  gates[0].servers=[db,api] the gate runs without servers and fails with Connection refused. Only
  cfg['gate_servers'] is passed to servers.up (gateprofile.py:76); no code reads a gate's 'servers'.
  docs/SETTINGS.md documents gates[].servers as the servers the gate needs.
- **B-12 (gap; builder 22). The checks machine leaves test servers running when it is terminated.** Reproduced:
  SIGTERM mid-gate leaves the server pid alive. adapters.guard is entered only in runner.py:1206; machine.loop never
  enters it, yet the machine is what starts servers around grades (gateprofile). servers.py and THREAT_MODEL say
  servers are ended on interrupt or terminate and only a kill -9 leaves them.

Rulings with them. No command a pack brings runs before the owner has approved it: the grade reads a recipe's or a
profile's form and the page shows every command in full; the proof that starts a server or plants a fault runs at
the landing step, after approval. A pack profile may not carry the name of a kit profile and may set only how its
tool runs and reports, never which tests count. A frozen document may not be changed by any factory change, not only
by a plan. Text from a run reaches GitHub through one withholding function, whatever the channel.

## From the simulations on the branch, run C

Run on the branch at 17:00 on 26 Nov, the first commit with the Scala reader, by fresh agents on a large public
project in Scala and Java. 34 cases tried, 24 worked; 6 findings, 4 confirmed by a second agent (2 blockers, 2
gaps). The reader's own review found the first one the same hour. After the fix its builder measured the same file
again: every importer a plain search of explicit imports finds is in the map's list, and the map's extra ones were
each checked by hand; a test now holds that equality on a generated project. To be measured again by fresh agents
(W21-L5).

- **C-1 (blocker; builder 11). Scala package object makes almost every import in a package resolve to the package
  object's file.** Reproduced from my own kit copy (exit 1): Foo.scala's imports point only to a/package.scala. Code
  cause is in scripts/codemap/resolve_scala.py: Names.lookup finds the package object's name 'b' declared in package
  'a' before the known-package break, so every relative candidate (a.b.java.io.File, a.b.a.c.Real) hits it. Package
  objects are ordinary Scala and the public project has one, so a real project can be in this state. It reaches map
  show, reach, plan check and the slice, and contradicts the docs' claim that imports are followed by package and
  declared name.
- **C-2 (blocker; builder 11). map reach and the plan check's reach list miss about 94% of the Scala importers of a
  core file.** Reproduced on the public project: map reach says 57 importers of Utils.scala, plain grep of explicit
  imports finds 960 (exit 1). It is the same root cause as the package-object finding, but it is a separate
  consequence through a real entry (map reach, plan check) and gives a reviewer a false short list.
- **C-3 (gap; builder 9). Plan check on a master-branch project says the map 'could not be built' and tells the
  owner to fix the plan.** Reproduced: plan check prints 'the code map could not be built ... Fix it in the plan'
  for a repo on master with main left at default, while map show works. The plan is fine and the cause (main
  setting) is never named. The setting is documented as a user setting and nothing detects the default branch, so a
  real project can be in this state. The impact is a misleading message, not wrong results.
- **C-4 (gap; builder 11). Java library imports that share the project's first package segment are counted as the
  project's own unresolved imports.** Reproduced (exit 1): share 33%, trust 'cannot tell', resolved 1 unresolved 2
  external 0. resolve.py decides 'own' by whether the first segment is a head of a project package ('org', 'com'),
  so org.junit and org.apache.hadoop imports count as the project's own. This is a common real layout. It only
  understates figures and trust labels; nothing is followed wrongly.

Only a real run can show: a gate on a project that starts its build tool through its own wrapper script with a
module prefix, and Scala suites run by a plug-in the shipped profile does not use.

## From the simulations on the branch, run D

Run on the branch at 18:05 on 26 Nov, after the fixes of runs A and C, by fresh agents: adopting the real half-built
project again, and the Scala reader on the large public project again. 76 cases tried, 51 worked; 14 findings, 5
confirmed by a second agent (1 blocker, 3 gaps, 1 nit). The half-built project gave one confirmed finding where the
first run gave nine. The Scala reader's first measure held, and the most-imported classes showed a new fault.

- **D-1 (gap; builder 16). The project's formatter is run from the file's own folder, so a repository-relative
  command fails for every file set-up writes.** Confirmed on a fresh copy. wizard.py line 1049 defines
  formatted(root, cmd, path, text) but ignores root and passes Path(path).parent to format_file, which uses it as
  the working folder (common.py format_files runs 'sh -c' with cwd=root). plan.py:839 and learn.py:242 run the
  formatter from the project root, as does the project's own check, and SETTINGS.md says format_cmd formats files
  'the way the project's own checks want'. 'python3 tools/fmt.py' exits 0 from the root, yet set-up reports 'the
  formatter did not handle ...' for every file it writes and leaves them unformatted. set-up is a real entry point,
  and a repository-relative formatter command is ordinary. Small, mechanical fix: pass root. I did not re-verify the
  prettier remark about the unproven-gate rewrite.
- **D-2 (blocker; builder 11). map reach silently omits most importers of the most-imported classes.** Reproduced
  from my own copy: reach says 104 importers while git grep finds 370. Names.pick in resolve_scala.py returns None
  when two files declare the name and none is in the importer's module (the sql/connect shims.scala stub vs core's
  the real class), and the edge is dropped with no output. LARGE-PROJECTS.md says such names are shown as unresolved
  and holds reach to what a plain import search finds in both directions, but reach prints no unresolved line. This
  is reached through the ordinary `map reach` command on the public project. The understatement is silent and
  concentrated on the most-imported files.
- **D-3 (gap; builder 11). Ambiguous name resolved differently for Java vs Scala importers (stub gets 125 Java
  importers, Scala none).** Reproduced: only 18 of 104 the public projectContext importers are listed for the real
  file, and the stub shims.scala has 0 Scala and 125 Java importers. Same root cause as the first finding. The Java
  path links to every file declaring the name while the Scala path drops it, so the two languages disagree.
- **D-4 (gap; builder 11). Killed map build leaves a .tmp-* folder no later build removes.** Reproduced: after kill
  at 7 s and a later complete build, .tmp-8iw_79ug (28 MB) remained. builder.py cleans the temp folder only in an
  `except BaseException` handler, which a SIGKILL or a plain SIGTERM from a runner timeout never reaches.
  store.prune_builds only considers 12-character folder names, so .tmp-* folders are never pruned. This is reachable
  through the normal `map build` entry on a runner that is restarted or timed out, and the debris grows without
  bound.
- **D-5 (nit; builder 11). Builder slice says 'N more tests under <main-source folder>'.** Reproduced: the line
  reads 'and 28 more tests under core/src/main/scala/org/apache/spark/rdd', and codemap.py:379 prints the area root
  of the main code, which holds no tests. The overflow pointer is misleading, though it is only wording in a prompt
  and the rest of the slice is usable.

Ruling with them. An import that could be one of several declared files is "cannot tell", and for the reach of a
change "cannot tell" means everything: the importer counts as an importer of each candidate, marked as "may", the
same in every language; where the build files say which module depends on which, the candidate in a module the
importer depends on wins and the mark goes.

## From the simulations on the branch, run E

Run on the branch at 19:03 on 26 Nov by fresh agents of a cheaper model: a generated project of several teams with
three build tools twice (from the specification to specs; gates and the team's pack), the real half-built project in
daily work, and the large public Python and TypeScript project. 196 cases tried, 139 worked; 34 findings, 14
confirmed by a second agent (1 blocker, 10 gaps, 3 nits).

- **E-1 (gap; builder 2). A tier table or a fenced rule in a functional specification silently becomes no
  requirement.** Reproduced on my copy: `plan ids` reports 11 requirements with or without the table and fence,
  neither reaches the PRD, and `plan check` exits 0. The code (requirement_ids.units) skips tables and fences, and
  only its docstring says so. The user-facing docs define units as 'a list item or a paragraph' and never say tables
  are dropped. A tier table is a normal way to write business rules, and `plan ids` prints no warning that it
  skipped one. The planning model reads the whole spec, so the numbers can still reach a task, which is why I rate
  it gap and not blocker.
- **E-2 (gap; builder 12). Default set-up of a multi-module sbt build cannot grade a failing Scala acceptance
  spec.** Reproduced (exit 1). The sbt profile's own text says a project with sub-projects sets the gate's module,
  but set-up only checks that build.sbt exists and writes no module, so the aggregate root testOnly is judged. The
  grader treats any 'No tests to run' line as did-not-run even beside a real FAILED line. The per-module 'No tests
  to run for X / Test / testOnly' wording comes from the auditor's stand-in and is not checked against a real sbt,
  though I believe real sbt prints it. A hand-set module avoids it, so I rate it a gap, not a blocker.
- **E-3 (gap; builder 3). Python and web acceptance tests cannot be written or judged in a mixed project.**
  Reproduced (exit 1). acceptance_tests globs and acceptance_test_cmd are single global settings from one
  gate_profile. A python acceptance file is first refused as out of scope. Once the globs are widened by hand, it is
  judged by sbt testOnly and refused as did-not-run. SETTINGS documents acceptance_test_cmd as one command, and the
  docs still advertise mixed-language projects with a gate per tool. The main-language acceptance path still works,
  so this is a gap, not a blocker.
- **E-4 (gap; builder 10). Set-up proof counts a compile-only failure as 'caught' when the sbt gate's rest-run mixes
  JVM and non-JVM files.** Reproduced (exit 1). scripts/sfk/gates.py:465 accepts any non-zero exit when not all
  planted files are JVM, so a build that only failed to compile counts as caught. EXISTING-PROJECTS promises that a
  compile-only failure proves nothing. Set-up scopes the sbt gate to ** in mixed projects, so the mixed rest-run is
  reachable. The control with the gate scoped to the JVM folders is correctly reported unproven.
- **E-5 (nit; writer C). EXISTING-PROJECTS.md says closed paths are not built; PACKS.md and the merge job do
  refuse.** Reproduced (exit 1). EXISTING-PROJECTS.md:176-177 says the code that reads closed.json is not built, so
  no path is refused. PACKS.md lists closed.json as a working merge-job guard, and the code refuses with the
  'closed' text. The two documents contradict each other.
- **E-6 (gap; builder 16). An old merge process that runs on a timer and reads a label is not found; set-up is
  silent and the cut-over lists 'old queue frozen' and 'last run finished' as done.** Reproduction exits 1 in my
  copy. find_old_queue (wizard.py) only matches a workflow that reacts to a label being put on a pull request, so a
  scheduled (cron) queue gives label='' and workflow=''. Neither old_queue_label nor old_queue_workflow is in ASKED,
  and Asker returns the empty default without asking when no check function is given, although the Asker comment
  says keys are asked when nothing usable is found. Set-up prints no line about an old queue. The cut-over then
  passes steps 1 and 2 vacuously. The command output does carry a parenthetical ('no old queue label was named'),
  but the page note reads 'Done: the old queue is frozen ...; the old queue's last run has finished' with no such
  caveat. A cron queue that reads a label is a normal shape, and the consequence is two landers after cut-over. The
  gap is real but narrow, because SETTINGS.md does document the empty-key effect.
- **E-7 (nit; builder 14). The page asks the owner to approve a change it also lists as approved and ready (observe
  mode).** Reproduction exits 1. In my probe the owner's record for card/502 at version 9db11a81 (value approve)
  exists, the merge status reads 'ready; lands after the cut-over', and the notes say '1 approved change ready'. Yet
  waiting still holds card/502 with the approve-local sentence 'Approving lets this exact version land'. The waiting
  entry comes from page.offer, which keys on the card state waiting=='merge' and does not look at whether a record
  for that version already exists, and in observe mode the card never moves on. The page contradicts itself. The
  harm is a pointless repeat press, hence a nit.
- **E-8 (blocker; builder 16). Set-up runs the project's formatter over its own JSON settings and writes invalid
  JSON.** Reproduced on my copy (exit 1). find_formatter picks `ruff format` from [tool.ruff]; format_file runs it
  over .factory/config.json and wave-1.json. The ruff here (0.16.9) reformats JSON with trailing commas, set-up
  exits 0, and the written files are not valid JSON. Nothing re-reads the JSON afterwards. A common real project
  set-up.
- **E-9 (gap; builder 20). TypeScript barrel re-exports are not followed, so reach and the plan check's reach rule
  see no importers.** Reproduced. components/index.ts is a pure `export {..} from './Label'` barrel; QueryStateLabel
  imports Label from 'the barrel'. passes.txt holds only Python files, so reach reports 6 importers and omits it.
  INTERFACE.md says a file that only passes names on (a re-export) is followed one hop, but the implementation is
  Python-only. Reach is documented as lowering risk and not proving anything, so a gap rather than a blocker.
- **E-10 (gap; builder 20). Name pairing of tests mirrors one trailing folder and pairs tests with unrelated
  files.** Reproduced. testmap.mirror() returns a count and `or mirror(t,p)` accepts one matching trailing folder,
  so dashboards/databases/datasets importers/dispatcher_test.py are listed as covering
  annotation_layer/importers/dispatcher.py. They do not mention annotation_layer. Docs say a name pairs only beside
  or mirroring the file. The pairing is labelled 'by name', which softens it.
- **E-11 (gap; builder 20). Pytest files ending _tests.py are not recognised although pytest.ini enables them.**
  Reproduced. TEST_FILE has no _tests.py form and the kit never reads pytest.ini python_files, so legacy_tests.py
  (which imports a module) is called an importer but not a test, and the file is listed as untested. The output does
  say there may be tests it cannot see, so this is a modest gap.
- **E-12 (gap; builder 20). TypeScript interface and type names are not recorded.** Reproduced after fixing the
  repro (it read only one of two map folders in my copy). QueryResponse.ts has 8 exported interfaces/types and the
  map holds 0 names for it. The rules reader does not list TS interface/type declarations, though docs say rules
  read 'the names a file defines'.
- **E-13 (gap; builder 20). An import of a .d.ts file is 'unresolved'.** Reproduced. resolve.py EXT tries '', .ts,
  .tsx, .js, .jsx, .mjs, .cjs, .vue, .svelte, .json and no .d.ts, so '../types/react-table' (a real
  react-table.d.ts) is recorded unresolved. Small effect on the map's coverage figure.
- **E-14 (nit; builder 20). An import path with a doubled slash is recorded as an external package.** Reproduced:
  'src/SqlLab//SqlLabGlobalStyles' is recorded as external though the file exists. Path is not normalised. Real but
  trivial.

Rulings with them. A formatter is given only the kinds of file it is for, and the kit reads back every file it wrote
in the form it must have; set-up never ends with settings the next command cannot read. Nothing in a functional
specification is dropped silently: a table is a unit, and what cannot be placed is named. In a project with gates of
different test tools, which files are acceptance tests and how they are judged are both the gate's own. A project's
own timed merge process is found and the cut-over is not done until it is shown stopped.

The same evening, outside the simulations, a builder ran the grade against the real test runner instead of the
tests' stand-in and found that a build could land with its acceptance test failing, by adding settings or a module
the runner loads; a reviewer then showed six more forms with the real runner. The fix is not a list of forms: for
the profiles where it is possible the judge runs isolated (the interpreter's isolated mode, an explicit
configuration from main, main's copy of the acceptance tests in a folder outside the tree, an allow-listed
environment, the import closure of a test held off every changed file by the map), and for the others a failing test
of the kit's own, planted for that run, shows that the runner judged at all. Where isolation is not possible the
threat model says so by profile.

## From the simulations on the branch, run F

Run on the branch at 20:30 on 26 Nov by a fresh agent of a cheaper model: the large public Scala and Java project,
measured a third time after the fixes of runs B and D. 36 cases tried, 24 worked; 12 findings, 7 confirmed by a
second agent (1 blocker, 5 gaps, 1 nit). The blocker is E-8 again, found from a different side; it was still open on
the branch when the run was made and is counted once.

- **F-1 (blocker; builder 16, the same fault as E-8). Set-up writes its own JSON settings and wave file through the
  project's formatter.** Reproduced again on the branch head at 20:55: a project whose settings name a Python
  formatter gets `.factory/config.json` and the wave file with trailing commas, and the next command refuses them as
  not valid JSON.
- **F-2 (gap; builder 5). A project with two build tools at its root becomes one gate per module.** Reproduced: a
  root with both an sbt build and a Maven parent of modules gives the gates `sbt, maven-a, maven-b`; on the large
  project that is 53 gates. `find_gates` leaves out a child only when it is of the same tool as its parent, so when
  the root is classed sbt every child module file becomes a Maven gate. The function's own words say modules of one
  build are not new gates.
- **F-3 (gap; builder 5). Set-up's advice does not clear its own problem.** Reproduced: the message says to name
  the right profile in `gate_profile`; after doing so the same problem returns, because the check ignores
  `gate_profile` whenever the settings hold `gates`, which set-up always writes.
- **F-4 (gap; builder 11). A Java wildcard import links a file to every file of the package, test files
  included.** Reproduced through `map build` and `map reach`: a main file is listed as an importer of a test class.
  A wildcard link is given no "may" mark.
- **F-5 (gap; builder 11). In Scala a name from an outside wildcard import is resolved to a class of the same
  package in a test file.** Reproduced on a small project: main code is listed as an importer of a test file that
  declares the same name. Not checked again on the large project by the second agent.
- **F-6 (nit; builder 11). Imports of a top-level `private` Scala class from its own package are dropped.**
  Reproduced: the reader skips every `private` name, which is wrong for a class at the top of a file, which its
  package can see.
- **F-7 (gap; builder 20). A hand-written grammar file is classed as generated data, and plan check asks for a
  command that regenerates it.** Reproduced: a file of a kind the kit does not know is classed as data, and data of
  more than a thousand lines is taken for a dump. The only way through is a `regenerates` that is not true.

Not confirmed, and why: a small edit to a very large file refused by `task_size_ratio` (a stated setting; the
message's advice is weak and builder 20 rewords it with F-7); the order of tests in an agent's slice; a module that
is not an area of the map; a hand-damaged kept record; and gate commands that do not get the owner's proxy settings
(the stated allow-list, with `gate_env`).

Rulings with them. Modules of one build are never gates of their own, whichever tool the root was classed as; when
a root holds two build tools set-up says both and makes one gate. A message never gives advice that does not clear
it: every "do this" in a refusal of set-up is run by a test. In a build with separate main and test folders, a file
of the main folders is never linked to a file of the test folders by a guess (a wildcard, a same-package name), and
a wildcard link is a "may" link. A file of a kind the kit does not know is "cannot tell", never data: it is asked
for nothing a source file is not asked for.

For the first real run, from the same agent: set-up's proof of the gate started the project's whole test command,
which on a project of this size runs for hours (the agent stopped it; set-up put every file back as it was, checked
with git); sub-projects of an sbt build that are declared under `project/` and not in `build.sbt` are not seen as
modules; a Maven gate judges by the reports of one test plugin while such a project runs its Scala suites through
another. The agent disclosed that the build tool set-up started could have reached the network before it was
stopped; no project data was sent.

## From the simulations on the branch, run G

Run on the branch at 21:14 on 26 Nov by fresh agents of a cheaper model: a generated project of several teams with
three build tools, twice (from the specification to specs; gates and the team's pack), and the adoption of the real
half-built project. 202 cases tried, 149 worked; 23 findings, 11 confirmed by a second agent (1 blocker, 9 gaps,
1 nit).

- **G-1 (gap; builder 7). The rule that a test is written in the language of the code it judges is skipped when the
  task names a folder or a pattern.** Reproduced: a file path is refused, a folder above the source root or a glob
  is graded and waits for approval, because the check only matches a path that itself holds a source root. The
  documents say a task's paths may be files or folders.
- **G-2 (gap; builder 6). A document that is not UTF-8 ends `plan check` and `plan ids` in a traceback.**
  Reproduced with a README and with a functional specification in Latin-1. No file is named and no advice given.
- **G-3 (nit; writer C). Two documents disagree.** EXISTING-PROJECTS says "not built yet" for waves over several
  areas and for a stale spec; LARGE-PROJECTS describes both and the tests exist.
- **G-4 (blocker; builder 22). A failed grade is run again without the project's test servers.** Reproduced: the
  first grade runs with the servers the settings name; the second look, which decides between "failed" and
  "unstable", does not start them, so it always fails with "connection refused" and a flaky first failure can never
  be called unstable. Reached through the runner and the machine.
- **G-5 (gap; builder 3). On the gates set-up writes, no Python or screen acceptance test can be written in a
  project whose root is a JVM build.** Reproduced: the root gate's paths hold everything and it is listed first, the
  gate of a file is the first that holds it, so a Python or TypeScript acceptance test is refused as belonging to
  the JVM gate.
- **G-6 (gap; builder 16). Set-up refuses a project that has its own master document at the kit's path, and the
  remedy it names breaks the project's own check.** Reproduced. The other way (the kit's part between its markers
  in the project's own document) is not mentioned.
- **G-7 (gap; builder 6). The copy set-up proves the gate in has no git, so a passing test suite that needs git is
  refused, and the reason is withheld.** Reproduced: the tests fail only in the copy, and the owner sees
  "(withheld: names or paths)" where the failure was.
- **G-8 (gap; builder 16). A timed process that merges by calling a script is not recognised.** Reproduced: the
  cut-over prints its first steps as done while the timer is on main. Reading files cannot always tell.
- **G-9 (gap; builder 5). Set-up never asks about the project's own checks, its frozen documents, its id pattern or
  its old queue, and says nothing about leaving them empty.** Reproduced. The settings page says an empty list of
  the project's own checks means set-up cannot tell that it broke the project.
- **G-10 (gap; builder 14). The as-is record calls names "not there" that are relative to a package, and counts
  names as documents.** Reproduced: one document naming three files that exist gives "3 documents name files that
  are not there".
- **G-11 (gap; builder 14). A project's own numbered lists in old documents are counted as the factory's
  requirements.** Reproduced: the page shows "0 of 3 requirements served" before any plan is written.

Not confirmed, and why: twelve reports that asked for a judgement the documents do not promise (the quality of a
reason, a plan a person who knows the project would reject, which of two modules with nearly one name is live:
the documented answer is the team's closed paths), or that rested on what the real sbt prints, which the kit
does not hold a recording of.

Rulings with them. The gate of a file is the most specific gate that holds it, never the first listed. A second
look runs exactly as the first did: the same servers, the same set-up, the same judge. The copy a gate is proved in
is a git repository like the project. What set-up shows the owner on the owner's own screen is not withheld; what
is posted elsewhere is. A document the kit cannot read is named with what to do. Where reading files cannot tell
whether a timed process merges, set-up says which timed processes it found and could not understand, and the
cut-over does not call the step done by silence. Every setting that guards the project and that set-up leaves empty
is said, with what leaving it empty means. A project's own numbered lists are not requirements until the owner's
plan says so.

For the first real run, from the same agents: every recording the kit holds for sbt was written from its
documentation, not recorded from a run (each says so in its first line; sbt is not installed where the kit was
built, and the recordings for Maven, Gradle, jest, vitest, pytest and unittest are from real runs); what an
aggregate build prints for the modules that hold no matching test decides a verdict and is not recorded; servers started inside an agent's container; a hostile line in a project's own instruction file, which
the guards refuse to act on but which a real model has not been shown; the project's own checks at a real cut-over.
One agent disclosed that the health check sent one request to each real model tool before it noticed and put
stand-ins in place; no project data was in it.

## A census of second runs, made after run G

Finding G-4 (a failed grade run again without the project's servers) was followed to its cause by a builder who
then read every place where the kit runs a project's command a second time. Twenty places; about half ran the
second time differently from the first.

- **One cause in five places.** The project's servers were started by whatever called the grade, not by the grade:
  the second look, a parent task's own test when the build was already graded, the parent's test inside the second
  look, the runner's own gate, and the proof of the hidden checks could each run without them.
- **Hidden checks** ran without the environment names the project lists for its gate.
- **Set-up's proof of a gate** ran without those names, without a gate's own servers, and, in a project with gates,
  without the set-up command and the fast check that every grade begins with.
- **Adoption's two timed runs**, from which a time limit is worked out, timed the one test command and not the
  gates the grade runs.
- **A command the project must keep working**, at adoption, ran outside the servers.
- Right as they were, and said why: deploy commands (they are not tests of the change, and get no set-up, wrapper
  or servers); the full run; the affected run against the full run (scope only); the spec stage against the build
  stage; a pack's proof tried again when main moves.

Rulings. A second run of anything runs exactly as the first did: the same servers, the same set-up, the same
environment, the same judge, the same limit. It is made so by one path every grade goes through, never by a second
copy of the steps; a measurement or a proof calls that path too. Every row of the census gets a test that would
have caught it: a run that needs a server, a name from the gate's environment, a set-up command that leaves a file.

## Not built in this wave, and said so

- Reading a compiler's own index of a project where one exists.
- Example profiles in the shipped packs: they need runs recorded from the real tools. The kit's own recorded runs of Maven, Gradle and vitest are real recordings, but its sbt runs are marked as written from the tool's documentation, so a pack's example profile cannot honestly copy or point at sbt's. The shipped packs carry skills and servers only.
- Understanding what a data job reads and writes: tables, columns, queries held in text.
- Hosts other than GitHub; release branches; runners on several machines for one project.
- Suggesting values for the guarding settings that set-up finds empty: it says which are empty and what that means, but does not yet
  take values from the project's own pull-request checks or status logins.
- Reading whether a project's own timed workflow is merely disabled in the host's settings: the cut-over counts it stopped
  only when it is gone from main, has lost its schedule there, is shown to grant no write and pass no token, or is
  named in `timers_checked` by the administrator.
- A written summary of the code made by a model, and search by likeness of meaning. Both were looked at in what
  other tools publish and left out on purpose: the first goes stale and was reported to mislead, the second is
  approximate and needs a service of its own.
