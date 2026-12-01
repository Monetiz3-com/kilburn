# Build wave 13: what an executed simulation of a complex new project found

This is a plan, as of 26 November 2026, for wave 13 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

A team ran the kit end to end on a realistic new product (many requirements, three waves, risky and plain tasks, three
outside services, two builders at once), with the real code and scripted agents, and then injected failures step by
step: more than eighty cases in three slices. Separately, four readers harvested every recorded failure from two
earlier projects (their chats and their repositories), and the 113 lessons that were not yet recorded for the kit were
traced to the code. This wave is what both found. The simulation ran on the code as it stood before waves 11 and 12,
so the first step of every item is: reproduce it on the current head, through the real entry; if it is already fixed,
name the test that proves it and move on; if not, fix it with a test that fails without the fix.

What is not here on purpose: findings that only a real run can settle are added to the README's last section, and
ideas that no failure asked for are left out. A rule enters the kit when a real failure or an executed case needs it.

## For builder 1 (flow, runner, merge job, guard)

- **S-F1.** A missing or unreadable hidden-check folder was charged to the builder: seven builds, a re-cut and the
  other model on every card, and the page never said why. Treat it as the machine's fault, like a red main: no attempt
  used, the card waits, one page item in plain words.
- **S-F2.** An agent that fails by itself (changes nothing, crashes) went straight to the park after three tries,
  skipping the re-cut and the other model family, while the park text claimed both had run; the card text also carried
  a local log path. One way out of attempts for every cause, through the ladder; the park text says what actually ran;
  no path in owner-facing text.
- **S-F3.** A lost sign-in needs the owner, and the page said nothing was waiting for them for twelve hours. A sign-in
  wait is an owner item at once ("the building AI is signed out; sign in again on the computer that runs the
  factory"); a usage-limit wait says there is nothing to do and when it tries again, in local time.
- **S-F4.** "Two model families and one reviewer account" was accepted at one stage and refused at the next. One rule,
  in one place, for the spec stage and the build stage.
- **S-F5.** An acceptance test that imports the code it judges was accepted when the import was wrapped so that a
  missing module gave no error. An import of any module that the task's paths could create counts, by name against the
  paths, whether or not the file exists yet.
- **S-F6.** After a drop, the tasks that depended on it appeared as an owner item with no explanation and no way
  forward. Name the work in words and offer the two choices that exist: drop them too, or restore the dropped card.
- **S-F7.** A refused attempt by an agent to change files outside its task, another task's tests or the factory's own
  settings left no trace the owner could see. One plain line on the card and on the page for each such refusal.
- **S-F8.** A red main could not be repaired by the factory's own urgent path: every change was "not run: main red",
  including the fix. The machine's own urgent card for main is graded and landed while main is red, and only that
  card.
- **S-F9.** A change to the acceptance lines, paths or goal of a task already being built never reached its card. A
  task's own fields are tracked like its requirements: the card goes back with the reason.
- **S-F10.** Main moving cancelled the owner's approval of unrelated cards, so a normal press was often lost. A clean
  merge of main keeps the owner's record, as it keeps reviews, by the same carry rule.
- **S-F11.** An edit to a planned card by an outsider or by an agent account was not flagged once the card was past
  intake. It is flagged at every stage, and the card waits for a person.
- **S-F12.** A harmless search for a word that looks like a secret's name halted the whole team. Searching for a word
  is not reading a secret: the guard blocks reading the file or printing the value, not a search for the name; and a
  block of this kind stops that one run, not every agent.
- **S-F13 (from the lessons).** The owner's set of choices is written in five places. One definition, used by the
  comment, the page, the release, the record values and the handler, with a test that they agree.

## For builder 2 (page, release, machine, records)

- **S-P1.** Every owner item must be pressable from the page as set-up leaves it. Set-up never set the address the
  buttons post to, so the page said "buttons are off" while every sentence said "use the buttons". On the machine path
  set-up writes the address (from the cloud set-up's output); in practice mode the page says exactly how the owner
  decides there, in one sentence, and no sentence anywhere points to a button that is off.
- **S-P2.** The owner could not approve the spec of a risky card: the page offered one item name and the machine read
  another. Every kind of thing the owner approves (a plan, a risky spec, a card, a release, a lesson, a choice) is
  offered and read under the one naming function, with one test per kind through a machine pass.
- **S-P3.** A failed production release was invisible in "waiting for you" and in the daily summary, and sat for a
  week. It is the page's third first-item (by the ruled order) and the summary's first line until the owner chooses.
- **S-P4.** The notice that the queue had stopped was cut off the page, and only cards counted toward the owner's
  limit. Plans, releases, lessons and choices count; the notice is in the top block.
- **S-P5.** Every decision the machine had already acted on stayed on the page as "the owner's record was refused: not
  waiting". An applied record is never shown as refused.
- **S-P6.** The owner's records and the applied marks lived in a folder inside the working copy, untracked: a replaced
  machine lost the owner's presses, and the kit's own files then made `plan open` refuse. The store's default place is
  outside the repository; nothing the kit writes for itself counts as a change to the project.
- **S-P7.** Failure pages gave no reason and no next step: raw time stamps, item names like `card/503`, hashes, texts
  cut with "...". Every page line follows the three parts; times are local and relative ("two hours ago"); an item is
  named by its title.
- **S-P8.** The page promised approving plain cards together and offered one press per card. One press approves every
  plain cleared card listed in that sentence, each for its exact version; risky ones stay one by one.
- **S-P9.** Lessons never reached the owner: proposing one was a terminal command, and two cards that missed the same
  way with different tests never grouped. A proposed lesson is a page item; grouping is by the reason, not the test's
  name.
- **S-P10.** A week away: the same summary every day, a count that left out releases, no ages. Each waiting item shows
  how long it has waited; the summary counts everything that waits and says what changed since yesterday.
- **S-P11.** A card title with markup was shown raw on the issue page. Cleaned there as on the HTML page.
- **S-P12.** The page offered a production release while main was failing, and staging had deployed failing versions.
  No staging and no promotion offer for a version whose main status is failing.
- **S-P13.** A wave file with a cycle that reached main by hand stalled the queue with a silent page. Any refusal by
  the queue is a page line in plain words.
- **S-P14.** After a plan change the page said "narrowed" for a card that had gone back for another reason, and a
  re-cut that was refused also read "narrowed". The page says why a card went back, in words, from the recorded
  reason.
- **S-P15.** Hand-opened and re-sorted cards that stop showed only "a person has to look at it". Each shows its reason
  and the one thing to do.
- **S-P16.** "Held too long" sat under waiting-for-you with no button. It offers its choices.
- **S-P17.** A plan whose check fails showed only "checks fail"; a parked plan showed two items with the same title
  and different buttons; "accept" landed a plan while its label said approval was still needed. One item per plan, its
  reason in words, and labels that say what a press does.
- **S-P18.** The issue page is cut at a length that lost the roadblocks. The owner's items and the first-item block
  come first and are never cut; what is cut says how much was left out.
- **S-P19 (from the lessons).** After a release, nothing reads back what is actually running. A setting names a
  command that prints the running version; staging and production are verified only when it prints the version just
  released. After a rollback the old version is verified again, and a rollback that lands on an unhealthy version asks
  the owner at once.

- **S-P20 (from the status audit).** The "nothing has been checked since" note was written only when a card
  existed, so a factory with no card yet could be silent for ever and say nothing. A silent runner or machine is
  shown on the page whether or not a card exists. **Done when:** with no card at all and the last mark three hours
  old, the page's first item says nothing has been checked and which side has not run; at five minutes it says
  nothing; putting back the early return for "no card" fails a test through the machine pass.

## For builder 3 (set-up, plan, documents, skills, learn)

- **S-D1.** Unplanned work was switched off unless the owner knew a setting. Set-up switches it on for a new project
  and says so; during adoption it stays off until cut-over.
- **S-D2.** Refusals met on the command line were in file and task-id words (`task 4: needs paths`). The three-part
  form for every refusal the plan chat can show the owner.
- **S-D3 (from the lessons).** A lesson line gains its reason: "Next time I see <signal>, I will <action>, because
  <what it protects>." A rule whose reason is narrower or wider than the rule is the commonest way rules went wrong in
  the earlier projects; the check refuses a lesson with no reason.
- **S-D4 (from the lessons).** `doctor` says a guard is "installed, not yet seen working" until it has been seen to
  stop something in a real run; never "supported".
- **S-D5 (from the lessons).** A pull request by a builder states what remains unproven, in one section, and the page
  shows it beside the card. The build skill asks for it; the check refuses a pull request without the section.
- **S-D6 (from the lessons).** A verdict on the page says who gave it: "checked by one AI", "checked by two different
  AIs", "not checked". No bare "passed".
- **S-D7.** The README's last section gains what the lessons name for a real run: a live request after each release,
  one rollback drill, deleting practice tokens, the monthly cost of the machine, GitHub's request limits with several
  agents.
- **S-D8 (from the lessons).** The owner skill gains three practices code cannot hold: no date is promised before one
  task has landed and been timed; a ruling names what was read; a repeated request means the first was lost.
