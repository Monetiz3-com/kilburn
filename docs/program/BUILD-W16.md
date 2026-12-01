# Wave 16: what the independent count found only partly proven

This is a plan, as of 26 November 2026, for wave 16 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

The status auditor counts a task as proven only when a line can be removed and a test fails, through the real path.
These are the tasks it found partly proven, in its own words, each with the builder who owns it. A line here is
closed by a test that fails when the named thing is removed or when the named input gets through, never by words.
The reviewer of that builder gives the verdict; the auditor counts again without being asked.

Rules for this wave: fix first; one push per line; `python3 tests/fast.py` on the merged tree before every push;
say which line was removed to prove the test.

## Builder 1

- **T2.** In the runner's `elif waited` branch, replacing `for k in counted: state[k] = ...` with `pass` makes a
  usage-limit wait cost an attempt, and no test fails.
- **T25.** The cloud template check returns no problem for an API created by quick-create, a launch template that
  gives a public address, and a function permission with no source named.
- **H10.** The built-in secret scan misses `{"db_password": "..."}`, `DB_PASS=...`, `PGPASSWORD=...` and
  `{"token": ...}`.
- **S-F7.** The runner overwrites the refused change it remembers, so the page shows only the last one; refusals of
  the kinds kit, factory-files, outside-worktree and unknown-target carry a raw local path; the test covers
  task-paths only.
- **S-F13.** The release card's choice list on the command line lacks `restore`; no test through the command line.
- **S-D2.** The refusals of opening a change (waits, only its own files, nothing to open) are bare one-line errors
  with no next step.
- **S-D6.** The merge job's result is a bare "passed" (the machine prints "#2 passed"); no test.

## Builder 2

- **S-P1.** In practice mode, halt items still say "Press the button" where there are no buttons.
- **S-P3.** The page's "Waiting for the owner" says nothing for a failed release; the production status looks back
  twenty landings, so the item is gone after twenty.
- **S-P5.** The test asserts wording the page no longer uses; removing the "already applied" line still passes.
- **S-P6.** Records default to a folder beside the repository on the same disk (lost with the machine); the cloud
  record store is never copied into the machine's store.
- **S-P7.** The page still cuts first items and roadblocks with "…" and names releases by commit hash.
- **S-P12.** A staging pause skips the main-is-failing check, so an untested or failing main is staged and offered.
- **S-P18.** Owner items stop at eight with "and N more"; first items and roadblocks stop at eight silently; long
  lines end in "…".
- **AD10.** A gate failing twice on main is said nowhere (adoption is silent and the page note is empty).

## Builder 3

- **H2.** Spec grading accepts an accept command of the form `run the test || test -f <file>`.
- **H3, H7.** The practice-mode guard (see the ruling sent on 25 Nov: close globs, the factory command line and
  the owner's commands inside an agent's run by structure; say the rest in words; show real mode refuses). Also:
  no test performs an actual builder merge; the local cases of the H7 attack test share one context after a halt
  and pass on "halted".
- **H6.** The stale note returns nothing when no card was ever opened; removing that guard fails no test.
- **H9.** The page writes "Computed from main <hash>"; the plain-words check passes "approve the pull request on
  GitHub" and a raw command line.
- **AD3.** The formatter is not run on the plan-open pointer lines and the lessons proposals; removing it from the
  settings file fails no test.
- **AD4.** The old agent accounts, old checks, frozen documents, id pattern and lander are neither found nor asked;
  the hand-over still says "name the logins"; adoption prints "put them in the settings" with no builder to do it.
- **AD6.** The summary and the reports lack the project's own id.
- **AD7.** The as-is description is still data in the plan folder; no "ten that matter" list on the page.
- **AD8.** The second tool's table has no project skills folder; old skills in the other tool's folder are not
  reported.
- **AD22.** Removing the page's adoption-findings line, or the "nothing landed" line, fails no test.
- **AD24.** Doctor still lists steps-left as a problem after a correct set-up.
- **AD25.** No page before set-up; "The gate was proved…" is fixed text even when the proof did not run.

## Builder 4

- **T32.** No removal case for ten steps of the walk: the owner answers the question; the spec is checked and
  reviewed; the spec lands on main; the builder builds; the gate passes on the rebuilt build; the machine waits for
  the owner's record; a second plan adds; the owner's record lands the card; the page shows it done; and the
  half-built walk's "the old queue lands it".
- **AD18.** The half-built walk starts from ready-made rules and writes the settings by hand; with the hand-over's
  hold reason removed it still passes four of four.
- **Found by builder 4.** A card held for a cut or edited record offers the owner no choice on the page, only words
  saying to choose retry; the demo ends with one step not done. The hold must be an owner item with retry and drop.

## Second list, from the audit of 25 November, 23:00

Rulings first:

- **A record that decides is believed only from the account that makes it** (the machine's, or the runner's on the
  runner path) **or from the owner's own signed record**; never from a builder's or a reviewer's account. This
  covers the cut-over's steps, findings marked handled, observations, the heartbeat, state comments and the opening
  mark.
- **The judging command is run without a shell**, and its first word may not be a shell or a command-runner. The
  search for "another way to pass" in the command's text is replaced by those two rules. The guard that matters
  stays: the build runs every acceptance test the spec added, itself.
- **The assistant the owner chats with acts as the owner.** The factory's guard does not watch it. The guide says so;
  the tokens live only in the terminal that runs the loops; the skills tell the assistant never to approve, land or
  release, and to hand the owner the line instead.
- **Two agent accounts are enough in practice: the owner's own login may land work.** Doctor says "practice only".
  In real mode set-up and doctor refuse a landing account that is the owner's own or the runner's.
- **The practice sentence is held as an exact copy**, not by a pattern.

Then the lines, each with its builder:

- **Builder 6.** Records believed from agent accounts (a cut-over record by the builder's account; a findings mark by
  the reviewer's). AD29: a newer unrecorded pull request on the task's branch makes the card lose its own. AD28: the
  opening line posted by an account that is not the runner's. The page does not say why marks are not believed when
  no machine account is named.
- **Builder 2.** A project with no old queue or no old agents cannot finish the cut-over. Two adoption lines still
  say "press the button". The "and N more" lines are untested. The page shows no cut-over step until step one is
  done. And the product gaps the half-built walk finds.
- **Builder 5.** Install writes its files without the project's formatter. Six messages still tell the owner to edit
  the settings. The practice sentence. The page's display of refused changes for four refusal kinds.
- **Builder 1.** H2 at the spec stage: wrapped forms of the judging command.
- **Builder 4.** AD18: the half-built walk reaches the first landing by the factory with no waiting step; removal
  cases for rulings three and four and for the counting of merges. The fast set on Python 3.9, under three minutes
  on four cores.
- **Builder 3.** The first-hour guide, re-cut around the chat; the landing account in real mode.
