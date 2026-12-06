# Build plan: the landing after 0.9.0 (beta)

This is a plan, as of 30 November 2026, for the landing that follows the 0.9.0 (beta) release and its patch releases; the maintainers keep it, and its status is planned. Each known issue of [KNOWN-ISSUES.md](../KNOWN-ISSUES.md) has a line here, with what will be built or, where nothing will be built, what stays stated. [The roadmap](../ROADMAP.md) says which version each line belongs to; a target is a target, not a promise.

## What the landing builds

- Real work with two accounts through a GitHub App, so that the agents do not act under the owner's own sign-in.
- Partial work areas for very large repositories.
- The plan check reading other languages.
- The cost line on a GitHub-review approval.
- The guard's stated limits narrowed, each by a change named in its line below.
- A check that a project's own instruction files let the factory write (requirement R25 of the Master PRD).

## The known issues, one by one

### KI-1

No build: practice mode stays a guard, not a wall, and real mode's container stays the stop. It is a limit by design, stated with its workaround, and it is reviewed again at 1.0.

### KI-2

Planned for 0.10.0: real work with two accounts through a GitHub App, so that the agents' GitHub acts are not the owner's own sign-in.

### KI-3

No build: the first real container run in 0.9.x closes it, when it shows that an agent inside the container does not reach the owner's sign-in files and does not write an approval file. Until then the line stands.

### KI-4

No build: the first real Codex card in 0.9.x closes it, when the pre-tool hook is shown refusing a named command on a real run and the refusal is recorded. Until then the guard for Codex rests on Codex's own settings.

### KI-5

No build: a real Claude Code session in 0.9.x shows whether the installed skills load; the install page follows what it shows.

### KI-6

Built now: the guard refuses the git commands the threat model lists when they print a patch over a tree that holds a credential file. Planned for 0.10.0: the reads of an older commit that are only made harder today (a read by object id, an archive, a bundle), each with a test.

### KI-7

Built now: the guard refuses a change of folder to the home folder in the spellings it knows. Planned for 0.10.0: judge the folder a command changes to once it is resolved, instead of matching spellings, with a test for each spelling the review finds.

### KI-8

Planned for 0.9.x: the new home names the file it left out, and says how to add it.

### KI-9

Planned for 0.9.x: each publishing tool that a report names goes into the list of refused commands, with a test.

### KI-10

No build: the scrub keeps its stated list of shapes; the limit is reviewed again at 1.0.

### KI-11

Built now: the other family's review of every risky build and the hidden checks stand against it. Planned for 0.9.x, as an interim step with KI-29, not built yet: read the runner's result from a file the code under test does not write. Planned for 0.10.0: the same for every test tool the gate reads.

### KI-12

Narrowed in 0.9.3, not lifted: a spec's acceptance line that names no test, command or check is refused, and a plan's is noted (the setting `plan_acceptance`); what a named test or command proves is not judged, and 1.0 is reviewed against the first real runs.

### KI-13

No build: the plain-build check follows `jobs.checker.side`, not the profile or `require_two_families`; 1.0 is reviewed against the real runs.

### KI-14

No build: the rules and `monitor_cmd` exist; the rule that the repository takes no text from strangers stays, and 1.0 is reviewed against the real runs.

### KI-15

No build: the relay option exists; 1.0 is reviewed against the real runs.

### KI-16

Planned for 0.9.x: one release and one rollback drill run on a practice project, and the result written into the real-run list.

### KI-17

Planned for 0.9.x: the real-run check for two passes at once is made, and the page says what it showed.

### KI-18

Planned for 0.9.x: where the approval key lives is checked on a real set-up, and the page says what it showed.

### KI-19

Planned for 0.9.x: adoption is walked on a real project copy, and the real-run list records it.

### KI-20

Built now: doctor and the plan step refuse a plan, show or apply command that names a path or a script after an interpreter. Planned for 0.10.0: resolve the show command on the checks machine's path and refuse it when it resolves into the repository.

### KI-21

Planned for 0.9.x, documentation: the threat model and the known issues say what still trusts a reviewer-token holder and the runner's account, and that GitHub accepts the required `factory/*` checks from any account with write access while the kit's own landing and checks look at who posted them. Planned for 0.10.0, with the GitHub App: the line that names a review's family is written by one place only.

### KI-22

Planned for 0.9.x: the cause of the demo's failure in the sealed runner is found on a real machine, and fixed or said.

### KI-23

Planned for 0.9.x: more of the build servers' signs are read, with a test for each.

### KI-24

Planned for 0.10.0: the cost line on a GitHub-review approval.

### KI-25

Planned for 0.10.0: approvals are keyed by the repository's name, with the records moved once.

### KI-26

Planned for 0.9.x: one command that undoes what set-up wrote, listing before it acts.

### KI-27

Planned for 0.9.x: the kit makes the new plan itself after a stale one.

### KI-28

Planned for 0.9.x: the page says when no loop has run for a time, and what a usage limit is waiting for.

### KI-29

Built now: your approval and, for a risky build, the other family's review of the diff stand against it. Planned for 0.9.x, as an interim step with KI-11, not built yet: refuse a judge command in a path that a change can edit, and read the runner's result from a file the judge cannot write.

### KI-30

No build: the two checks stay heuristics and are said so; the limit is reviewed again at 1.0.

### KI-31

Planned for 0.9.x: doctor compares each project's skill copies with what that project's own install would write, so that two projects do not report each other's copies as out of date.

### KI-32

Planned for 0.10.0: with the GitHub App, a review posted outside the relay is told apart from one the relay wrote, and only the second counts as a family.

### KI-33

No build: the two-account rule is the rule; the limit is stated and reviewed again at 1.0.

### KI-34

Planned for 0.10.0: a run outside a box says on the card that it has no family stamp, and the rules that need two families refuse it.

### KI-35

Planned for 0.10.0: judge an existing script by the file it names and its imports, not by word lists alone.

### KI-36

Planned for 0.10.0: refuse a program that names the work area's git folder and runs `git`, with a test.

### KI-37

Planned for 0.9.x: the guide gives the owner the choice of a pull request trigger and the page says what each costs (publishing guide, step 5); no default is changed.

### KI-38

Planned for 0.9.x: the guide and the conduct page say how to ask a maintainer for a private address.

### KI-39

No build: Windows through WSL stays stated; reviewed again at 1.0.

### KI-40

Planned for 0.10.0: the records that stay on one computer are written where a takeover can read them, and the old runner's agents are stopped at a takeover.

### KI-41

Built in 0.9.3: a table with a header and a rule line is cut into one requirement for each row (the header is none), and a table made one requirement before stays as it was, with its rows beside it marked `row of R-n`, until a replan names the rows. What is left: a table in HTML, or with an escaped `|` in a cell, is one unit, and the old table's requirement is retired only by that replan.

### KI-42

No build: the first real card in 0.9.x shows whether the chat's sandbox blocks the network; the first-hour page says what to expect, and the answer is written into the real-run list.

### KI-43

Planned for 0.9.x: the quoted line is shown with the lines around it, and a line inside a comment or a test file is marked as such before the owner answers.

### KI-44

No build: the guard reads what a command names, and the limit is stated with its workaround; it is reviewed again at 1.0, with KI-1.

### KI-45

No build: the options of ordinary tools are not judged by design; the threat model's section on a tool's own options lists what is judged, read by a test from the guard's own tables, and a report of a loader option that is missing from the list is added to it.

### KI-50

Planned for 0.9.3: set-up does not open a settings pull request that equals `main`.

### KI-51

Planned for 0.9.3: `plan open` goes on to the end on a large `main` in one run.

### KI-53

Planned for 0.9.3: the cut-over does not list the factory's own spec pull request as held.

### KI-54

Planned for 0.9.3: set-up's list of older settings is read whole and ends without blank lines.

### KI-56

Planned for 0.9.3: the release step sets the published version, as the guide says.

### KI-57

Planned for 0.9.3: the search of names is split below git's limit.


### KI-58

Planned for 0.9.3: a name in a large file is asked on a large project as on a small one.


### KI-59

Planned for 0.9.3: `plan check` says which requirements it did not reach and how to go on.


### KI-60

Planned for 0.9.3: set-up, `doctor` and `status` say what they are doing while they read a large project.


### KI-61

Planned for 0.9.3: the list for whoever administers GitHub is grouped and names the few that look like secrets first.


### KI-62

Planned for 0.9.3: set-up runs the scan once.


### KI-63

Planned for 0.9.3: a refused set-up leaves nothing in `.git`.


### KI-64

Planned for 0.9.3: set-up and `doctor` give one figure for the disk.


### KI-65

Planned for 0.9.3: the question shows the names in groups.


### KI-66

Planned for 0.9.3: the list names only what the kit made.


### KI-67

Planned for 0.9.3: `oldplan take` leaves out closed tasks and fills a blank field from its heading.


### KI-68

Planned for 0.9.3: the retry line of a parked card is the page's choice.

### KI-69

Planned for 0.9.3: a blank mode is refused by `doctor`, with the sentence that says to set it to `practice` or `real`.

### KI-70

Planned for 0.9.3: a section supplied in a reply reaches the review roles as well as the builder.


### KI-71

Fixed in 0.9.3: a change to the requirements, the dependencies, the must-not and undo lines or the risk of an approved task sends its card back, a task moved to another wave keeps its card, and a risk label is added, never removed by the queue: a risk the wave stops naming is said once on the card for an owner to act on.


### KI-72

Planned for 0.9.3: the settings page says the real most, and the count follows it.


### KI-73

Planned for 0.9.3: a card is done only when its change is on `main`.


### KI-74

Planned for 0.9.3: a hand-over published on `main` is accepted when it is started.


### KI-75

Planned for 0.9.3: the report says that the measure was missed, and the wave is not called met.


### KI-76

Planned for 0.9.3: the card stays open until the pull request is known.


### KI-77

Planned for 0.9.3: the cost line counts only the runs of the wave's own cards.


### KI-78

Fixed by P2 in 0.9.3: a review sends the work back only when it names a blocker (`docs/program/BUILD-0.9.3-C.md`). A review that names none is asked once more, then the owner accepts it or drops the card, and its remarks go on one follow-up card. What remains: a nit written as a valid blocker line still costs a round, any `R-<n>` is accepted on a card that did not come from a wave file, and a plan's review keeps the old reading.

### KI-79

Fixed in 0.9.3: the hours a card took are said as unknown when the landing is dated before the card was opened, never as a negative number.

### KI-80

Planned for 0.9.4: a read-only line of the doctor that lists the cards marked done whose merged pull request has a base other than the project's own main. It changes nothing; no card already done is re-judged.

### KI-85

Planned for 0.9.4: narrow what the planning chat's terminal holds; the plan is written when the row is taken up. Until then the first-hour guide gives the advice in the row.

### KI-86

Planned for 0.9.4: the owner's home folder is found without a password database on Windows, before agents run there.

### KI-87

Planned for 0.9.4: a step shares the lists an earlier step of the same pass has already read, taking care that a question card opened meanwhile is not shown a step late.

### KI-88

Planned for 0.9.4: the analysis leaves the files hidden from agents out of what it reads and gives, and a paragraph or a note kept from one before it was hidden is not given.

### KI-89

Planned for 0.9.4: set-up and `doctor` say in one plain line when the project's folder belongs to another login, and what to do: clone it from GitHub into a folder of the login that runs the kit.

### KI-81

Partly built in 0.9.3: a tool whose name is a shell and that is not `Bash` is blocked by its name, on every system (the rule `shell-tool`); a tool the guard does not list, such as `WebFetch`, stays unjudged, and a table of the other tools, each named and judged, is a separate task for 0.9.3.

### KI-82

Planned for 0.9.x: the first real run, on a practice repository with real model tools and a real GitHub, right after 0.9.3 is published and before 1.0.0; the row and the README's status line change when it has happened.

### KI-83

Planned for 0.9.4: with the review-verdict limit, a card that stopped at it ends as `verdicts`, which counts as a failed candidate of its goal (`planning/goals.py` keeps the row, and a test keeps it unwritten until then).

### KI-84

Planned for 0.9.4: `protect --apply` checks that GitHub offers protection before it proposes the owners file, so a refusal leaves no pull request behind.

