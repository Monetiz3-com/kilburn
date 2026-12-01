# Build wave 12: what an independent audit found unproven

This is a plan, as of 26 November 2026, for wave 12 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

An auditor outside the build judged every task from the code alone. Its standard: every "Done when" line has a test
that exists, passes, and goes through a real entry (the runner, the machine pass, the merge job or the command line).
On the head of 25 Nov 14:51 UTC it found the lines below unproven on tasks that reviewers had passed. Each is a fix
here. The rule for all of them: the proof is a test through the real entry that fails when the guarded code is
removed; say in the report which line you removed to see it fail.

## For builder 1 (flow, runner, merge job)

- **A1 (T2).** After a wait, an attempt that was started and not used is given back. Nothing tests it: removing that
  code breaks no test. Prove it through the runner.
- **A2 (T12).** "A wave file on a branch opens no card" has no test. Prove it through the queue with the file on a
  branch and not on main.
- **A3 (T31).** The task asked for a report of what went and why with the line counts, and for every unreached module
  to go. Two modules are still imported by nothing. Remove them or show what reaches them, and put the before and
  after counts in the change note.
- **A4 (T7, T8).** "An agent's account is never the owner" rests on one check when the config loads. Add the second
  line of defence where it is used: the merge job and the record reader refuse an approval whose author is an agent
  login, whatever the config says. Test through the merge job.
- **A5 (T14).** A changed requirement voids the reviews of the cards that serve it but not the owner's records for
  them. It must void both. Test through the merge job: an owner record written before the change does not land the
  card after it.
- **A6 (G9).** "The same failure twice moves up the ladder without a third run" is proved only by calling the decision
  function with hand-made facts. Prove it through the runner and the machine pass.
- **A7 (G5).** The task says a wait never counts as an attempt; by a later ruling the fourth network wait in a row
  does. Make the wave file say what the code does (the coordinator edits the wave file; you add the test that a
  usage-limit or sign-in wait never counts however many there are).

## For builder 2 (page, release, machine, cloud, adoption)

- **A8 (T16).** "The page opens with no network" is tested on rows built by hand. Prove it on a page produced by a
  machine pass.
- **A9 (T20).** With no page issue set, the "last sent" mark is still a local file. Either keep the mark on GitHub by
  another route or do not send without a page issue and say so once; no local mark decides anything.
- **A10 (T22, G3, H6).** Three tests about the page's first item are red or were made green by reordering; the auditor
  found them failing. Make them pass on the ruled order and add the one test that states the whole order through a
  machine pass.
- **A11 (T25).** The template check refuses an open network rule on the machine but accepts other ways in: an open
  gateway, a function anyone may call, a public address. Refuse each, with a deliberately wrong template for each.
- **A12 (T27).** "A risky task starts the risky builder's model" is tested with the risky flag passed by hand. Prove
  it from a risky manifest on main through the runner.
- **A13 (G6).** "A gate slower than the default limit is given the measured one" is tested on a helper with a hand-set
  measurement. Prove it from `adopt` through a machine pass.
- **A14 (H7).** Set-up never writes the public key setting, so a machine set up by set-up accepts unsigned records.
  Set-up on the machine path must ask for it, write it, and refuse to finish without it; prove through set-up then a
  machine pass.
- **A15 (H11).** The task's own attack test is red: a hand-opened urgent card still lands by the short path. Fix the
  code.
- **A16 (T13 as amended).** Not built: the as-is file marks each check's evidence class and orders the first wave;
  set-up picks another label when the factory's label is already in use.
- **A17 (H1, T21).** If the idle fix regressed, its test would hang the suite instead of failing. Every loop test has
  a pass limit and fails with a message.
- **A18 (T17, T19).** "A record already applied acts once" is caught only by unit tests of the reader. Prove it across
  two machine passes.

## For builder 3 (set-up, install, plan, documents, skills)

- **A19 (T10).** "The hidden folder appears in no agent prompt" is not tested; only the environment and the guard are.
  Test the prompt of every role.
- **A20 (T11).** Four refusals do not name the file and line: an id that is gone, an unserved requirement, a wave too
  large, an unfinished marker. Make each name them and assert it.
- **A21 (T15).** Missing: a test that walks the maintenance kind through its steps, and one that a defect with no
  failing test does not reach the build.
- **A22 (G2).** "After a complete set-up `doctor` is clean" is tested on the config check only. Run `doctor` itself
  after set-up.
- **A23 (G8).** The first-wave rule runs only from the command line: the machine's grade of a plan and the queue call
  the plan check without the project kind. One call path, with the kind, everywhere.
- **A24 (R1).** The README's last section lacks the four items wave 11 named for a real run, and nothing tests that
  the section and the ledger agree. Add the items and a test that every item the wave files mark "real run only" is in
  that section.
- **A25 (H2).** A judging command that runs no test at all (it only checks that a file exists) is accepted. The judge
  must be seen to run each added test: require each test's own result line in the output.
- **A26 (T33).** The "Built today" column counts tests that exist, not tests that pass. A step is Built only when its
  tests passed in the run that filled the column; the check fails when a named test is red.
- **A27.** `test_setup.Doctor.test_each_token_must_log_in_as_its_account` is red since the practice-strength line was
  added: fix the test's project, not the assertion.

## For builder 4 (the walk)

- **A28 (T32).** With the grade forced to "pass" the walk still passed every step; the urgent step held a check that
  can never fail; no lesson is ever proposed (the step passes on an empty proposal); the first step's settings are not
  used by later steps. For every guard of the agreed process, removing it fails the walk at its own step by name; the
  lesson step proposes a real lesson from a real repeated miss; the walk runs on the settings set-up wrote.
