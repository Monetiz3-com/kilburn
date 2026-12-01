# Build wave 14: adopting a half-built project without one hand edit

This is a plan, as of 26 November 2026, for wave 14 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

A team executed the adoption of a real half-built project end to end on a private copy of it: a project with a
test gate, task ids and merge process of its own, documents with a check of their own, and work in flight. The old process was never written to, which is
the first thing adoption must get right. But the baseline needed ten hand edits of the settings file, turned the
project's own checks red twice, and could not finish the cut-over without stopping the factory by hand. For the owner
this is the case that matters most, so this wave comes before the rest of wave 13. The standard for the whole wave is
one test: the half-built walk goes from install to the first task landed by the factory with no file edited by hand
and the project's own checks green at every step. First reproduce each item on the current head.

## Rulings that shape the wave

- **The owner is a name they approve under, never an account an agent uses.** With approval by records the owner
  needs no GitHub login at all: set-up asks "what name will you approve under?", refuses an empty answer, and refuses
  a name that is one of the agents' accounts, saying to choose another. An approval made under an agent's account
  is never the owner's, under records as under reviews. (Amended on 25 November: the first wording let the owner's
  login also be an agent's account, which would let an agent approve as the owner. The older rule stands.)
- **The kit's own task ids are card numbers and stay so. The project's ids are names shown beside them.** The
  project's id pattern applies to the ids in the plan only. The page, the summary and the reports show the project's
  own id and the title; the card number is the detail.
- **While the old process lands work, the factory lands nothing.** Work the factory has built and the owner has
  approved waits, and the page says "ready; lands after the cut-over". The hand-over to the old queue is off unless
  the project switches it on and its queue's own rule can be met. This replaces the earlier default and removes the
  deadlock the simulation found.
- **The factory may land changes to its own files during adoption** (its settings, its plan folder, its lessons, its
  own marked section of a document), by its own lander, because nothing of the old process is touched; everything else
  waits for the cut-over.

## Rulings made while the wave was reviewed

- **Where a cut-over that went backwards sits on the page.** After a found secret, a failing main and a broken
  staging or production; before "nothing has been checked since". A found secret is always first.
- **A mark is read by the account that makes it.** Staging, production and "ready; lands after the cut-over" marks
  are made by the machine's account and are read by that account only, whoever computes the page.
- **Every step of the cut-over can be reached.** No step may need a later step to be true first; a command a step
  sends the owner to must accept the state that step is in.
- **The factory's own open changes never block the cut-over.** "The old agents have stopped" leaves out pull
  requests the runner recorded opening.
- **What the page says is what the next pass does.** Undoing a cut-over, a stopped factory, services that did not
  start: the page reads the same source the machine and the runner act on, on both paths (checks on the runner and
  checks on the machine).
- **The proof of a task's guard is in the fast set.** A removal proof marked slow only is not a proof builders run.
- **Landed is a fact; approved is another.** A factory change that someone else merged is on main, so its task
  counts as landed (bound to its branch's id, its checks read from the runner's account only). If that version did
  not have the factory's approval, the page says so in words as an owner item ("merged by <who> without the
  factory's approval"), and the item stays until the owner records it handled.
- **With no machine account named, no release or merge mark is believed**, and the page says why.
- **Settings on main that cannot be read stop the command**; they never fall back to the local file.
- **Anything that starts a model is an agent for real mode.** The classifier and the monitor, when their command is
  a model, start under the same one guard as builders and reviewers.

## For builder 3 (set-up, install, plan)

- **AD1.** Install before set-up edited the project's instruction files and turned its own check red, because an old
  settings file made it look like a set-up project. An existing instruction file is never touched without the recorded
  opening decision, whatever settings file exists. The set-up skill and the README say: set-up first, then install.
- **AD2.** Set-up refused the owner's login three ways with no way forward, accepted an empty owner list (so nobody
  could approve), and could not be run a second time. Apply the first ruling; every refusal says what to do next; a
  second run with the same answers changes nothing.
- **AD3.** Every file the kit and its agents write failed the project's formatter, so main went red for the project's
  own checks at the first merge and the old queue refused the factory's work. Set-up asks for the command that formats
  files (finding it where it can), runs it over what the kit writes before anything is committed, and the agents'
  finishing instructions run it before every push. Set-up also leaves nothing in the owner's working copy that its own
  pull request brings.
- **AD4.** Set-up had no question for sixteen settings the project needed, and adopt told the owner to edit the
  settings file. Nothing asks the owner to edit a file: what can be found is found (the test tool from the project's
  files, the old queue's label, workflow and agent accounts from the old settings and workflows, the label collision,
  the gate's measured time) and shown for a yes; what cannot be found is asked in plain words; adopt writes what it
  measured into the settings through the same pull request.
- **AD5.** `plan open` put a pointer line into very many of the project's documents, a large share of them frozen, and the
  project's own check refused them. Pointer lines go only into the status documents the owner names at set-up (none by default),
  never into a file the project's check protects, and the owner sees the list before it happens.
- **AD6.** Keeping the project's ids broke the kit's own task ids; no pattern worked. Apply the second ruling.
  Requirement lines are read only inside the factory's own marked section of a document, so the project's numbered
  lists are never mistaken for requirements.
- **AD7.** The as-is file sat in the plan folder and was read as a wave file; the plan check failed on it. Only files
  named as wave files are wave files. The as-is findings are a short list in words on the page (the ten that matter,
  by a stated rule), not a 500-line file.
- **AD8.** `doctor` did not see the older kit's skills in the project's own skill folders, and set-up's closing list
  held a stray empty name. Look in every folder a model tool reads; fix the list.

## For builder 2 (adopt, cut-over, page, release)

- **AD9.** `protect --apply` was allowed, and recommended by `doctor`, while the old queue still landed work; it
  locked the old queue out of main. For an existing project set-up writes that the old process lands; `protect`
  refuses until the cut-over, and `doctor` does not suggest it before then.
- **AD10.** Adopt did not start the test services, measured the gate as failing, and said nothing. It starts them as
  the gate does, and a gate that fails on main as it is, is the first thing adopt says, in words.
- **AD11.** The factory's own plan card was invisible to the runner and the owner on an existing project, and observe
  mode left the factory's own plan with no way to be approved. A card the factory itself opens is always the
  factory's. Apply the fourth ruling.
- **AD12.** Work landed by the old queue was never counted as landed, because the kit reads only its own line in a
  merge message. A factory pull request that GitHub shows merged at its approved version is landed, whoever merged it.
- **AD13.** When the project's old checks were red on a factory change, the agent was not told why and the card burned
  its attempts. The first lines of each failing outside check go to the agent with the retry, and to the page in
  words.
- **AD14.** The cut-over deadlocked on the factory's own open pull request, and the only escape parked the card for
  good. Apply the third ruling; the cut-over pauses the factory's queue by itself and says so; a card whose pull
  request was closed by hand can be retried from the page.
- **AD15.** The page computed by the runner offered nothing for a release, because it read only statuses made by the
  account asking. The page reads each mark by the account that makes it, whoever computes the page.
- **AD16.** A health line counted the old process's open pull requests against the factory. Health counts only what
  the factory created.
- **AD17.** Staging failed because no secret command was set although no service needed a secret, and landings paused
  on an answer left at its default. A missing setting that nothing uses stops nothing.

## For builder 4 (the walk)

- **AD18.** The half-built walk becomes the proof of this wave: from install through set-up, adopt, the plan, observe,
  the first task approved and waiting, the cut-over, and the first task landed by the factory, on a project with its
  own formatter check, its own ids, an old settings file, old skills, a label already in use, open pull requests by a
  person and an old queue; no file edited by hand; the project's own checks green after every step; nothing of the old
  process written to. Each ruling above has a removal case.

## Second part: what three hunters found on the same project

Eighty more executed cases on the copy: install and set-up, living beside the old process, and the cut-over with the
weeks after it. In every one the old process's pull requests and issues were left untouched. First reproduce each on
the current head.

### For builder 3 (set-up, install, adopt facts)

- **AD19.** A test command refused by the gate proof left the settings, the lessons file and the plan folder written,
  and every retry was then refused. A refused set-up leaves nothing behind.
- **AD20.** A passphrase typed as a secret's name was accepted and committed. A secret's name is capitals, digits and
  underscores only; anything else is refused with the sentence that asks for the name, not the value.
- **AD21.** A gate that was too slow, a gate whose services refused the connection and a test command that does not
  exist all read "your tests fail on your project as it is". Each says what happened: too slow (with the limit and the
  time taken), services did not start, command not found. Set-up asks for the services' start command and the time
  limit when the project's files show it needs them.
- **AD22.** Adopt said it had set two settings and had not; its file differed on every run because it held timings;
  "the gate is unstable" appeared only in a terminal; a project with no factory landings said "0 landed" with no
  remark. Adopt writes what it says through the settings pull request, its file holds no timing that changes between
  runs, and what the owner must know is on the page.
- **AD23.** The plan templates set-up writes failed the plan check, so every machine pass said "nothing opens" while
  the page said nothing waits. An unfilled plan is an owner item: "the plan is not written yet", with the next step.
- **AD24.** Install over an already-red project check said nothing; with another project's skills in the shared folder
  `doctor` printed no line; a correct set-up ended with six PROBLEM lines; with the rules opened install printed
  "written" and then "refused, nothing was changed". Each says the true thing once: a check that was red before is
  named; counts are printed only after the checks pass; `doctor` lists a problem only when the owner can and should
  act on it now, with the step.
- **AD25.** After set-up the page said only "the factory writes this page", and before set-up there was no page.
  Set-up writes the first page: what is done and the steps left, in order.

### For builder 2 (adopt, cut-over, page, release)

- **AD26.** A secret found while observing disappeared from the page when the old queue landed the change, and the
  secret was then on main. A finding stays until the owner records it as handled, and what the old queue lands is
  scanned.
- **AD27.** A settings change on main that broke the kit's own rules stopped the machine with a silent page. When the
  rules on main are refused, the page's first item says the factory is stopped and why, in words.
- **AD28.** The factory acted on a pull request made by a person who used a factory account on a branch named like the
  factory's. A pull request is the factory's only when the runner recorded opening it for a card; the branch name and
  the account are not enough.
- **AD29.** A person's closed pull request on a card's branch parked the factory's card for good. A closed pull
  request the factory did not open is history, not the card's.
- **AD30.** In observe mode the page never said it was only observing, or what it saw. One line per observed change:
  "observing only: would have passed" or "would have failed because ...; the old process still decides".
- **AD31.** Two failed tests of main while the test services were down froze the factory for good, and the page said
  the opposite. A main that failed because its services did not start was not tested; and a red main always offers the
  owner "test main again".
- **AD32.** Whether a release changed data was a flag nobody set, so a release that dropped a column was rolled back
  by code. A change that touches a risky data path (the risk table's database paths) is a data change, whatever its
  manifest says; and a first failed release always has a way out on the page.
- **AD33.** The cut-over said "every step is done; the factory lands changes" when nothing could land, because main
  was not protected as the factory needs. That is a step of the checklist, checked like the others.
- **AD34.** A cut-over step once recorded as done was never checked again: the old queue's label came back and it
  landed a change mid cut-over; old required checks put back later blocked every landing silently. Every earlier step
  is checked again before a later one is recorded and on every machine pass until the cut-over ends; a step that
  stopped being true is the page's first item.
- **AD35.** `protect` believed the owner's local settings, not main, and locked the old queue out. It reads main, like
  everything that judges.
- **AD36.** The way back was printed and not supported: after following it every approved change stayed held for good;
  a garbled record silently restarted the checklist. `cutover --back` undoes the checklist and says so on the page; an
  unreadable record holds and says why.
- **AD37.** After the cut-over, a defect or urgent card opened by hand was ignored silently, because the project was
  still treated as being adopted. After the cut-over the project is an ordinary one: cards opened by a person with
  write access count.
- **AD38.** The owner's page did not show the cut-over at all. It shows the steps in words, which is done, which is
  next, who must do it, and each change that is held.
- **AD39.** Progress counted only the one requirement the factory wrote: "100% (1 of 1)" on a project with fourteen
  older requirements. At adoption the plan lists the project's existing requirements by their own ids, each marked as
  served before adoption or still open, and progress counts them.
- **AD40.** Old pull requests left open after the cut-over were stranded silently, and nothing retires the old
  process. The page lists what is left of the old process (open pull requests, its workflow, its labels and settings),
  each with what to do; removal is the owner's (no build may change them; W17-42).
