# Bringing an existing project

> **Kilburn**: From functional spec to finished software.

This page gets a large project you already have onto Kilburn, in eight steps with a first week laid out day by day, for
the team that works on it.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

## Before you start

This guide is for a team that brings a project it already has: large, built by several people, perhaps in more than
one language and with more than one build tool, with work that arrives as functional specifications written in the
language of the business. It says what the kit does with such a project today, what it only counts, how a
specification becomes tasks, how a team adds its own ways of working, what the first week looks like, and what is not
built.

Like the rest of the kit, nothing here has met a real run: it is tested against projects the tests make, and the code
reader was measured on one large private project ([LARGE-PROJECTS.md](LARGE-PROJECTS.md)). Where a part is still being
built, this page says "Not built yet" and what you can do meanwhile. The words used here (card, spec, gate, area,
observe mode) are in the [glossary](HOW-IT-WORKS.md#glossary).

## 1. What the kit reads, and what it only counts

The kit reads the code with a program, not a model, and keeps what it finds as the code map
([LARGE-PROJECTS.md](LARGE-PROJECTS.md)). How far it reads a file depends on the language:

- **Read by the language's own parser:** Python.
- **Read by rules** (the names a file defines and the imports it states): JavaScript, TypeScript, Java, Kotlin, Go,
  Rust, C, C++, C#, Ruby, PHP, Swift, Vue and Svelte (`scripts/readers/rules.py`), and Scala (both major versions,
  worksheets and sbt files; `scripts/readers/scala.py`, with imports followed by package and declared name, Java and
  Scala of one build together).
- **Only counted:** every other language. Its files and lines are known; its names and imports are not, so the map
  says it "cannot tell" who uses those files.

A Scala build is read the same way: an sbt `build.sbt` makes areas of its sub-projects with their tests inside, Scala
tests are found by place, name and import (scalatest, specs2, munit, utest, ScalaCheck, JUnit), and notebooks,
worksheets and query files are each counted as what they are (a notebook's code cells as code in its kernel's
language, its markdown cells as documents).
The Scala and Java readers were measured on a large public Scala and Java project: every importer of a central file
that a plain search found was in the map's list, and the map followed most of the project's own imports; a name
declared in more than one module goes to the module the build files say, or to each candidate marked "may"
([what was measured](LARGE-PROJECTS.md#a-large-public-scala-and-java-project)).

For a task whose files are in a language the map only counts, the slice an agent gets still lists those files with
their size and the test that names each, and says in one line that they were counted, not read
(`test_a_task_in_a_language_the_map_only_counts_gets_its_files_and_one_plain_line`). The map is on for an adopted
project, and for a new one as soon as `main` holds source code in a language the map reads (a README, a Dockerfile
or shell scripts alone do not count), so later waves are held against what earlier ones built
(`test_on_a_new_project_auto_is_off_until_main_holds_source_and_on_after`).

**Finding a business term in the code.** `factory map find WORD...` says where the words are in the code of one commit:
in names, then in paths, then in text, each hit with its file and line, ranked and bounded. Its first line says how
many hits there are and whether the text search was complete or cut
(`test_names_come_first_then_paths_then_text_each_with_file_and_line`).

**Old instruction files for coding agents.** Set-up hides every old instruction file it finds from the factory's agents
(a `CLAUDE.md`, an `AGENTS.md`, a folder of rules); it keeps none visible by its own judgement. It offers you single
lines that look like plain style rules, and a line is carried over only on your typed yes. Your own chats still see the
files: the hiding is for the factory's agents, not for a chat you open yourself. In real mode the agent works in a box
that holds its own copy of the project; the copy leaves the same files out, and the guard inside the box is given the
list and refuses the commands that would bring them back, as it does outside. Hiding is advice to a tool that loads
instruction files by their place: a tool pointed at a path reads what is there, and the history the box carries still
holds them. Not yet shown on a real run.

A project whose text is larger than the deploy scan reads is not scanned to the end. Set-up says so once, early, with how much it read: if you have checked yourself, type `I have checked: nothing here goes live` and that is kept as your own check, marked "partly read" in the record, on the page and in `factory doctor`; press Enter and the answer stays "not sure".

## 2. Gates: how the kit runs your tests

A gate is the command that judges a change: it runs the project's tests in a clean copy of the exact version of the
change, and the change lands only if the gate reads a pass; only a separate checks machine is out of the builders'
reach. Set-up proves the gate by planting a fault on purpose and requiring the gate to catch it
([FAULTS.md](FAULTS.md#4-a-test-that-cannot-fail-or-a-pass-claimed-without-proof)).

A gate reads its test tool's output through a profile, a file of `profiles/`: `python-unittest`, `python-pytest`,
`ts-vitest`, `ts-jest`, `sbt` (ScalaTest and specs2), `maven`, `gradle` and `shell`, each held by what its tool really
printed (`gate_profile` in [SETTINGS.md](SETTINGS.md)). A pack may add profiles of its own. A JVM test command may use
`{class}`, the class a test file makes.

Set-up proves each gate on its own: a fault goes into the code that gate guards, and the gate is proven only when its
own command fails (`test_a_gate_is_proved_only_by_a_fault_in_what_it_guards`). A project is proven when every gate it
has was (`test_a_mixed_project_is_proved_when_every_gate_is`); a source file no gate guards is counted and said, and
asks nothing. In a compiled language, a planted fault that stops the build from compiling proves nothing: it counts as
caught only when the run fails at the planted fault, not merely because the build broke
(`test_a_planted_fault_that_does_not_compile_is_not_a_fault_caught`). No test-runner profile is needed for this proof
(`test_a_scala_only_project_is_proved_when_its_tests_catch_a_planted_fault`). A gate whose tests were not shown to catch
it stops set-up with its name; you may accept it in plain words (`gates_unproven_ok` in [SETTINGS.md](SETTINGS.md)), and
the page then keeps a line saying so.

A wave's limit on new outside packages (`new_packages`) reads the JVM build files too: `build.sbt` and the sbt files
under `project/`, `pom.xml`, Gradle build and settings files and a version catalog, build plugins and Maven parents
included (`test_a_build_plugin_is_a_new_package_in_gradle_maven_and_a_catalog`).

The rule that an acceptance test may not load the code it judges holds for Java, Kotlin and Scala, by the import form
the gate's profile names: an import of the class, of its package or a selector naming it, its dotted name, and a test in
the code's own package are refused with the line
(`test_a_scala_test_that_loads_the_class_its_build_writes_is_refused_with_its_line`). A test file no profile reads
is refused. In a compiled language a test of a class that is not there yet does not compile; a spec may land the
smallest stub of that class (signatures and one statement that throws, listed under `stubs`), so the test compiles
and fails by running, and the build must replace it
(`test_the_stub_the_spec_lists_lets_the_test_compile_and_fail_by_running`).

**Several gates in one project.** A project with several build tools has one gate for each, in `gates`: a name, the
folders it guards (`paths`), its command, its set-up command and its own time limit. Set-up finds them in your build
files (sbt, Maven, Gradle, npm, pytest, each guarding its own folder) and asks you nothing about them; a project with
one test command keeps working with no change. A change runs the gates whose folders hold a file it changes and the
gates of the files that import those files, as far as the code map can tell. Where it cannot tell (the map is off,
cannot read a language, or a changed file is in no gate's folders) every gate runs, never fewer. The checks machine
runs every gate on `main` at least every `full_run_hours` (24 by default) and before a release, and that full run cannot
be switched off. Every one of these settings is read from
main, so a change cannot edit the gates that judge it.

**The test's surroundings.** A gate runs with a short list of your machine's settings (the path, the home folder,
the language and the like), so that nothing secret reaches the code under test. A JVM build needs a few more: name them
in `gate_env` (`JAVA_HOME`, `SBT_OPTS`, `MAVEN_OPTS`, `GRADLE_OPTS`, `NODE_OPTIONS`). It holds names only, the value is
the machine's own, and a name that looks like a secret (a token, key, password or credential) is refused. The build
tools keep what they fetched in caches (`.m2/repository`, `.ivy2/cache`, `.sbt/boot`, `.gradle/caches`, `.cache/coursier`, `.npm/_cacache`). Name a folder
on the machine in `gate_cache_dir` and every run starts from a copy of those caches in a home folder of its own,
thrown away after the run: a change's build can write only into its own copy, so it cannot leave a poisoned package for
the next run or for main. Only main's own full run, when every gate passed, replaces what the folder keeps. Only the fetched packages are copied: never a build tool's settings or credential files (`settings.xml`, `gradle.properties`, `.credentials`, `.npmrc`), which hold the passwords of private package hosts, so a change's tests never see them; a private host that needs a login is reached through a mirror that needs none, named in `sandbox.network_allow`. A copy and
not a shared read-only mount, because build tools write lock files and half-downloaded packages into a cache while they
read it and fail on a read-only one. In real mode the gate runs in a container with a closed network: a build that
has to fetch packages fails at its first download until you list the hosts of the repositories it uses in
`sandbox.network_allow` (for a Maven build, Maven's repository host; for sbt, its repository and Maven's; for Gradle,
its plugin portal; for npm, its registry), only the hosts, one by one. What a real run shows is in
[REAL-RUN.md](REAL-RUN.md), item 39.

**Which landed tests run.** By default every landed acceptance test runs on every change (`accept_scope`, `all`).
With `affected`, a change runs its own and those of landed tasks it reaches, and every one where the map cannot tell;
the full run of `main` still runs them all.

**Servers your tests need.** A server is a recipe your team writes in its pack on `main`
(`.factory/packs/<pack>/servers/<name>.json`): a command to start it, one that says it is ready, one to stop it, a time
limit and the servers it needs first. The kit starts the servers named in `gate_servers` around the grade and the
gate proof, and those in `agent_servers` for an agent that runs tests, and stops them after; an agent never starts a
server itself (`scripts/sfk/servers.py`; [PACKS.md](PACKS.md), [SETTINGS.md](SETTINGS.md)).

## 3. From a functional specification to tasks

Today the planning model writes the requirement, the product document and the waves of tasks from what you tell it,
and the plan check refuses a plan that is not finished: a task that names a path matching no file, a task that covers
more existing code than one builder can read, a requirement that no task serves
([LARGE-PROJECTS.md](LARGE-PROJECTS.md#what-the-plan-check-refuses-and-why)). On a large adopted project the planning
model plans one area first, after showing you what the map says and asking which part to plan; before it chooses, it lists the old tasks that span areas and asks you whether any blocks the first area, and a later wave may name several areas. Open issues and pull requests from before adoption are not taken over: to have the factory do one, plan it as a task.

**A home for your functional specification.** Put the document in `docs/plan/functional/<name>.md`, as you wrote it.
`factory plan ids <file>` splits it into units (a list item, a paragraph or a row of a table under a heading), gives each a
requirement id and a line in the product document, and keeps the ids beside it, so a second run gives the same ids. A
unit whose words changed keeps its id and is marked changed, and the kit follows it to the tasks that serve it as it
follows any changed requirement; a unit that is gone is retired and its id is never given again. A fenced block belongs
to the sentence before it; one with nothing before it is named, and the plan check refuses the document until
`<name>.not-requirements.json` says, with a reason, that it is not a requirement. The plan check refuses a document
changed since its ids were made (`test_an_edited_unit_keeps_its_id_and_is_marked_changed_and_no_other_is`).

**Tracing a requirement to the code.** Before tasks are cut, `docs/plan/trace.json` gives each requirement the files
it touches, each with a line copied from the file, or the words "nothing exists for this yet" with what was searched
for. The plan check refuses a file not on `main`, a line not in it, a line too short to prove anything or found in many
files, and a task whose files lie outside its requirement's trace without a reason
(`test_a_quote_that_is_not_a_line_of_the_file_is_refused`). A copied line proves the file is real and was not
invented; it does not prove it is the right file, and your plan screen says so.

**The planner's brief.** `factory plan brief` prints, in one bounded text, what the planner reads before cutting
tasks: the requirements, the trace, the map's top level and the areas the trace names, the notes and lessons for them,
and your team's glossary, all read from `main` (`test_the_glossary_is_read_from_main_never_from_the_working_tree`).

**Waves over several areas.** A wave may name several areas (`areas`, a list); every task's paths must lie inside one
of them (`scripts/sfk/plan.py`). A fault in one task of a plan on `main` holds that task and the others go on
(`test_a_task_with_a_cycle_an_unknown_dependency_or_a_repeated_id_is_held_and_the_others_open`).

## 4. Technical specs that cite real code

Today each spec writer, re-cut and builder gets the slice of the map for its task: the files, the names they define and
their tests ([LARGE-PROJECTS.md](LARGE-PROJECTS.md#what-an-agent-sees-of-it)). A spec holds a contract, the paths the
build may change, and acceptance tests that must fail before the code exists. Notes about the code that one card
learned reach later cards whose paths touch the same files (`scripts/sfk/notes.py`).

**Specs checked against the code.** A contract has a design part: five short lists, Changes, Adds, Follows, Data
and Tests, one file or `file::name` per line. It is required when the task changes files that exist on `main`
(`spec_design` in [SETTINGS.md](SETTINGS.md)). When the map is in use, the merge job refuses a spec that cites, under
Changes or Follows, a file not on `main` or a name whose word is not in that file, and gives the nearest real name; for
a language the map only counts, or a file too large to read, it says it cannot tell and refuses nothing
(`test_a_file_and_a_class_that_do_not_exist_are_refused_with_the_nearest_real_names`). The spec's checker is given
the slice of the map.

**A spec that the code moved under.** The builder and the build's reviewer are told which commits touched the task's
files since its spec landed, other than the task's own, with their subjects. A file or name the landed spec cites that
is gone sends that card, alone, back to the spec step
(`test_a_name_the_landed_spec_cites_that_is_gone_sends_that_card_back_to_the_spec_step`). All of it is computed from
git on every pass, never stored ([LARGE-PROJECTS.md](LARGE-PROJECTS.md)).

## 5. Your team's own pack

A pack is a folder on `main` under `.factory/packs/` that holds your project's own skills, conventions, servers,
test-runner profiles, glossary and closed paths (paths the team has closed to changes, each with a reason). `factory
pack list` names the packs, `factory pack check` says what is wrong with them, `factory pack add NAME` copies one the
kit ships (for sbt, for Maven or Gradle, for a React interface) and `factory pack open` opens the change for your own. A
pack changes only through a change of its own that you approve on the page, which shows every command it would have the
kit run, a server's start, ready and stop each in full ([PACKS.md](PACKS.md)). A builder's change can never touch it. A
convention whose `paths:` match a task's paths goes into the prompt of each role that writes a spec or code for it,
marked when the code its `from:` names is gone (`scripts/teampack/rules.py`). How to write one is in
[PACKS.md](PACKS.md).

**Closed paths.** A pack's `closed.json` lists paths with a reason in plain words. The plan check refuses a task that
names one, and the merge job refuses a task's change that touches one, each with the team's reason; the list is read
from `main`, never from the change, and a pack change is not held by it
(`test_a_task_that_names_a_closed_path_is_refused_with_the_teams_reason`).

## 6. Working beside your team

Bringing in the kit does not take over your process. `factory adopt` records the facts of the project: what landed,
what is open, which tests your must-keep command lists, and how long your gate takes. The factory then starts in
observe mode: it reports what it would have done and lands nothing of the project's while your own process stays in
charge. A step-by-step cut-over, checked from GitHub, hands landing over when you are ready, and says the way back
([HOW-IT-WORKS.md](HOW-IT-WORKS.md), [FAULTS.md](FAULTS.md#17-adopting-a-project-breaks-what-works)). Work already in
flight is left alone.

If your project has its own workflow that merges or pushes on a timer, set-up says so and puts stopping it on the
list for whoever administers GitHub. The cut-over's first two steps (the old queue frozen, its last run finished) are
not done while that workflow still runs on a timer on `main`: remove it or its schedule there; turning it off only in
GitHub's settings does not count (`test_the_cut_overs_two_steps_are_not_done_while_the_workflow_still_runs_on_main`).

Set-up looks at the repository before it asks anything: commits, source files and a build file say whether it is new
or existing, and it asks only for a repository with no code and a long history. It never writes starter code into a
repository that has code and never touches an existing README
(`test_a_repository_with_code_is_never_given_starter_code_even_if_the_owner_says_new`). Before writing anything it
lists the files it would add and each of yours it would touch. What only whoever administers GitHub can do is written
as one list to `.factory-records/<project>/for-whoever-administers-github.txt`, beside the project and never in it
(`test_an_existing_project_is_asked_only_what_an_owner_can_answer`). A key already in the project's settings file
before set-up is kept as the project's own (`own_keys`), and set-up names the ones that look like a setting of the
kit's (`test_a_key_that_was_there_before_is_the_projects_own_even_when_it_looks_like_a_setting_and_is_said`). A
document you list in `frozen_docs` may not be changed by a plan: the plan check and `factory plan open` refuse it
(`test_open_refuses_a_plan_that_changes_a_frozen_document_and_names_it`).

**A project that already has `docs/program/PRD.md`.** The kit keeps its own requirements there. Set-up stops before
writing anything and tells you to keep your file where it is: it prints the two marker lines to put inside it, with the
requirement lines between them, and changes nothing else in your file
(`test_set_up_says_so_and_writes_nothing_when_the_project_has_its_own_document_where_the_kits_goes`).

**People's open pull requests.** A card at its spec or build step is compared with the newest open pull requests of
people (any account that is not the factory's). One that changes a file the task's paths name is said on the page by
its number, as a note and never a hold, and given to the spec writer and the builder as a lead
(`test_the_builder_is_told_the_pull_request_inside_an_untrusted_block_and_is_not_held`).

**An old plan as evidence.** `oldplan look` says what the kit reads, `oldplan take` keeps one file as a proposal, and
`oldplan evidence` takes the chat's list of verdicts, task by task, each with a quoted line. The kit checks that a quoted
line is really in the named file and nowhere else, not that the task is done: a quote can be a comment, a test or the
only copy of a vendored line, and your typed list of the tasks that are not done is the only check of the verdicts. Read
each "already there" line on the screen before pressing Enter ([the known issue](KNOWN-ISSUES.md)).

## 7. The first week

A suggested order, using only what the parts above describe. The factory lands nothing in your real project before
the cut-over, except its own plan and lessons changes; the settings change you merge yourself; and you can stop after any day.

- **First day: a copy, and what the kit sees.** Push the project to a repository you can throw away and run set-up
  there (`factory setup`, then `factory doctor`). Set-up reads the repository, asks only what an owner can answer, and
  lists every file of yours it would touch before it writes. It finds a gate for each build tool and proves each by
  planting a fault; a gate it cannot prove is named, and you decide whether to accept it. Then look at the map:
  `factory map show` names the areas and the languages it only counted, with their share of the code, and
  `factory map find` with a few words of your business shows where those words live in the code.
  If your `main` holds a symbolic link whose target is outside the project (such as `../shared/config.yml` or a path
  under `/etc`), doctor names it before any job runs, as a problem: "PROBLEM this project's main holds a link that leaves the
  project: *path*: the factory does not work a project with such a link: replace it with a copy or remove it". The
  factory grades every change in a copy of the project, and a link out would let a test reach the computer outside
  that copy, so it refuses every change with the same words until the link is gone. The two ways out are the ones it
  names: replace the link with a copy of what it points at, or remove it. A link that stays inside the project is
  fine and is not named.
- **Second day: adopt the copy.** `factory adopt` records what landed, what is open, which tests must keep working and
  how long your gate takes, and proposes the measured settings in a pull request you read before merging. Add a pack
  if one fits (`factory pack add jvm-sbt`, `jvm-maven-gradle` or `react`), or open your own with `factory pack open`;
  either lands only when you approve it on the page.
- **Third day: one functional specification, one area.** Put a short specification in `docs/plan/functional/`, give
  it ids with `factory plan ids`, and let the planning model trace it to the code and cut tasks for one area.
  `factory plan brief` shows what it read, and `factory plan check` refuses a plan that cites lines that are not there
  or a task larger than one builder can read. The copy is adopted on the second day, in observe mode, so approved cards
  wait and land only after the cut-over: to see cards land on the copy, run `factory cutover` on the copy first. Each
  spec's design part is held to the map.
- **Fourth day: the real project, in observe mode.** Run set-up and `factory adopt` on the real repository. The factory
  starts in observe mode: your own process keeps landing, the factory's gate reports beside your checks and blocks
  nothing, and work already in flight is left alone.
- **Fifth day: the status page, and the decision.** Read on the page what the factory would have done, and what it
  says is held and why. If you want it to land, `factory cutover` walks the checked list one step at a time, stops at
  the first step not done, and says the way back. If not, nothing has changed in how your team works.

Where a step names something this page says is not built yet, that step does less than it will.

## 8. What is not built, and said so

- Reading a compiler's own index of the project, where one exists.
- A table made into one requirement before 0.9.3 stays one requirement until a replan names its rows (they are
  requirements of their own already); a table written in HTML, or one whose cells hold an escaped `|`, is one unit.
- Understanding what a data job reads and writes: tables, columns, queries held in text.
- Hosts other than GitHub; release branches; runners on several machines for one project.
- Search of the code by meaning. The map's search finds words; the `map ask` command has a model turn a question into
  search words first. A written description of the code made by a model is built and off by default (the setting
  `analysis`): the code's own ids mark it stale when the code moves, every quote in it is checked against the code by a
  program and by a second model, and it never decides anything. Plans use the code map, which a program makes.

## If something goes wrong

- A set-up or a check that says what it found is the kit declining on purpose and saying why, not a crash: run
  `factory doctor` and read the line it prints for the step you are on.
- A gate the kit cannot prove is named, not hidden: you decide whether to accept it (step 2).
- A link in your `main` that leaves the project stops every change until it is replaced or removed (step 7, first day).
- Nothing lands in your real project before the cut-over, except the kit's own settings in a pull request you merge, so
  stopping after any day costs you nothing.

## Next

- To show it to a design partner on a throwaway copy: [DEMO.md](DEMO.md).
- The quick start runs set-up on a project of your own: [QUICKSTART.md](QUICKSTART.md).
- What the code reader does on a large project, and how it was measured: [LARGE-PROJECTS.md](LARGE-PROJECTS.md).
- What only a real run can show: [REAL-RUN.md](REAL-RUN.md).
