# Build wave 11: lessons that were only words

This is a plan, as of 26 November 2026, for wave 11 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

An auditor took every lesson the kit claims to hold (the owner's projects, the Master PRD's rules, the stress test,
the rulings of waves 2 to 10 and this build's own mistakes: 218 after merging) and asked of each: does code enforce
it, with a test that fails without that code? 101 did. 72 were enforced on one path and not another, 19 were only
words in a skill or a document, and 17 were missing. It then attacked the ones that cost the owner most with nineteen
small tests; twelve attacks got through. This wave closes them. The same rules as [wave 2](BUILD-W2.md), and one more:
each task below names its attack, and the attack becomes a permanent test in `tests/test_attacks.py`, driven through
the real entry.

## H1. The machine costs nothing when there is nothing to do

- **Attack that got through:** with one change waiting for the owner, the machine loop was still awake after two
  hundred passes, because it re-posted the same "waiting" status every pass and counted that as activity. Nothing in
  the cloud template switches the machine off, limits its run time or warns about spend.
- **What:** a status is posted only when it changes, everywhere, through the one function that already does that.
  Waiting for the owner is not activity. The cloud template starts the loop and switches the machine off when the loop
  exits, sets a maximum run time, and creates a spend alert with an amount the owner gives at set-up.
- **Done when:** with a change waiting for the owner and nothing else to do, the loop exits idle; the template test
  refuses a template with no switch-off, no run-time limit or no spend alert.

## H2. A task's judge must judge

- **Attack that got through:** a task whose judging command was `true` passed the gate, and its build landed with
  nothing built. An import assembled from pieces of text got past the check that a test may not import the code it
  judges. Hidden checks are off unless someone turns them on.
- **What:** grading a spec refuses a manifest whose judging command does not run every acceptance test the spec adds
  (each added test path must be run by the command, shown by running it and seeing each test's own result line, not by
  reading the command's text). A test that builds a module name or path at run time from pieces is refused like an
  import. Set-up turns hidden checks on when the checks run on the machine.
- **Done when:** a spec with `accept: true` is refused; a spec whose command skips one of its tests is refused; a
  string-built import is refused with its line; set-up on the machine path writes the hidden-check settings.

## H3. On the owner's own computer, an agent still cannot land or approve

- **Attack that got through:** with checks on the owner's computer, set-up left the mode where a person merges on
  GitHub and the owner approves with a GitHub review. Nothing stopped an agent's account merging; it was noticed only
  afterwards. Agents were given the owner's home folder, which holds the owner's own GitHub sign-in.
- **What:** set-up never writes the mode where a person merges on GitHub: landing is always by the merge job under the
  machine's own identity, on the machine or on this computer, and the owner's approval is always a record. Every agent
  run gets a home folder of its own with no sign-in in it, and `doctor` refuses to pass when an agent's environment
  can read a GitHub sign-in other than its role's. The old mode stays only for a project that sets it by hand, and
  `doctor` then says in plain words what it gives up.
- **Done when:** after set-up with checks on this computer, a merge by a builder or reviewer account is refused, not
  reported afterwards; an agent run cannot read the owner's sign-in (tested by planting one in the owner's home
  folder); an owner's GitHub review does not count.

## H4. Attempts are counted from history, before the run

- **Attack that got through:** the attempt count lives in a comment that any account with write access can edit;
  resetting it between passes gave an endless run. It was also written only after an agent run, so a runner killed
  mid-run never recorded the attempt.
- **What:** the runner posts one short attempt comment before it starts an agent, and the number of attempts is the
  number of those comments by the runner's own account since the card's last release, counted each time; the state
  comment's own number is never trusted. A state comment last edited by anyone but the runner is refused and the card
  waits for a person, with the reason in words. The same for review rounds and waits.
- **Done when:** editing the state comment to zero changes nothing; a run killed after launch still counts; a state
  comment edited by a builder account parks the card.

## H5. One lander, one lock, no timer

- **Attack that got through:** three landers ship (the merge job as its own loop, the machine pass, and a hosted
  workflow on a ten-minute timer) with separate locks, so two could run at once. The owner's bill came from exactly
  such a timer.
- **What:** one lock name shared by everything that grades or lands. The stand-alone merge-job loop and the train
  refuse to start unless the config on main says which one lander this project uses. `init` writes no workflow with a
  schedule unless asked with a flag whose name says it costs money, and says the cost when asked. `doctor` lists every
  scheduled workflow in the repository as a problem, with the minutes it would use in a month.
- **Done when:** the merge-job loop refuses to start beside a machine pass; a second lander named in config is
  refused; `doctor` reports a workflow with a ten-minute timer and its monthly minutes; `init` with no flag writes no
  schedule.

## H6. The page is written wherever the checks run, and says when it is stale

- **Attack that got through:** with checks on the owner's computer nothing ever rewrote the page or sent the daily
  summary, and nothing flagged that the machine's last run was old.
- **What:** in runner mode the runner's pass writes the page and the summary as the machine pass does. The page's
  first line under "waiting for you" says when the machine and the runner last ran, and when either is older than two
  of its intervals it is the first item: "nothing has been checked since <time>", with what to do. A card waiting at
  the gate for results that never arrive has a deadline, after which it is a page item in words.
- **Done when:** in runner mode a pass rewrites the page; a last run older than two intervals is the first item; a
  card waiting for checks past the deadline is shown with its reason.

## H7. The owner's approval cannot be written by anyone else

- **Attack that got through:** an approval record names its own author and carries no proof. Anyone who can write the
  records folder approves as the owner.
- **What:** on the machine path a record carries a signature made by the approval function with a key that never
  leaves the owner's cloud account, over the item, the exact version, the value and the time; the machine holds only
  the public half (named in config on main) and checks it with the system's own `openssl`, refusing any record without
  a valid signature. On the owner's own computer, where there is no function, the record is written by one command
  that the agents' guard refuses to run and that an agent's separate home folder cannot reach; such a record is marked
  "local, not signed", the page shows that mark, and `doctor` says which of the two strengths is in force.
- **Done when:** on the machine path an unsigned or wrongly signed record is refused; a record for another version
  with a copied signature is refused; on the local path an agent run cannot write a record.

## H8. Nothing that decides lives only in a local file

- **Attack that got through:** the count of step errors and the side-wide waits are kept in local files; losing the
  file let an erroring card repeat for ever.
- **What:** every count, wait and mark that decides what happens next is on GitHub (the card's state written by the
  runner, or a status by the machine) and read from there on every pass. A local file may be a cache; deleting every
  local file changes no decision. One test deletes the whole local state folder between passes of the end-to-end walk
  and expects the same result.
- **Done when:** that test passes; the step-error and side-wait attacks fail to loop.

## H9. The owner never meets a command, a hash or an instruction to read GitHub

- **Attack that got through:** the owner still sees terminal commands for a parked card and a halted team, a halt
  message made of hashes, "open the card on GitHub and read its last comment" with raw technical text, and
  instructions to add a label. The test of owner-facing messages checked only their first words.
- **What:** the test scans every owner-facing text end to end for a command, a hash-like run, a label name, a setting
  name outside brackets and the words that send the owner to GitHub, and fails on any. Each such text is rewritten as
  what happened, what it means, and the choice the page offers. A halted team, a halted lander and a stuck card each
  become a page item with a choice the owner can press. Versions are shown as "version of <date and time>" with the
  hash in a tooltip-like bracket at the end.
- **Done when:** the widened test passes; the three halts appear on the page with choices and the walk presses them.

## H10. The secret scan catches the common shapes

- **Attack that got through:** the built-in scan missed a cloud API key, a password in JSON, a signed web token and a
  plain `api_key = "..."`.
- **What:** those four shapes join the built-in patterns, each with a test that it is caught and a test of a near miss
  that is not. `doctor` says whether a stronger outside scanner is installed and recommends it on the machine.
- **Done when:** the four are caught in a file, in a diff and in a card title; the near misses pass.

## H11. The factory reports its own failures

- **Attack that got through:** when main went red twice or a release rolled back, nothing opened work to fix it; a
  model had to notice.
- **What:** the machine itself opens one urgent card when main is red on its second run and when a release rolls back,
  naming what failed in words and the files involved, and never opens a second one for the same failure. Only a card
  the machine opened may take the urgent short path; a hand-opened card asking for it is sorted as any other.
- **Done when:** a twice-red main opens exactly one urgent card; a rollback opens one; a hand-opened "urgent" card
  does not get the short path.

## H12. Done means working in staging, and the plan carries its own limits

- **Attack that got through:** the page counted a task as done when it landed. Nothing capped tasks that were landed
  but not yet shown working, and the principles a wave must respect (how many new files, new outside packages, what
  number it should move) were prose.
- **What:** the page counts a task done only when the version that holds it is verified in staging (where a staging
  command is set); until then it is "landed, not yet shown working". The queue opens nothing new while more than a set
  number of tasks are in that state. A wave file may carry limits (new files, new outside packages) and the measure it
  is meant to move; the plan check requires them once the first wave has landed, the gate refuses a change that breaks
  a limit, and the wave report shows the measure before and after.
- **Done when:** a landed, unstaged task is not counted done; the queue stops at the cap; a change that adds a package
  beyond the wave's limit is refused.

## H13. Small checks for rules that were only words

- **What, each with one test:** `doctor` reports an agent token that can do more than its role needs; a test fails
  when the kit's code grows past the size its contribution rules state; a test fails when a setting in the defaults is
  read by no code, or code reads a setting that has no default; `doctor` refuses when the repository's address differs
  from the one in config; `doctor` reports whether the repository is public or private, and what hosted checks cost in
  each case; the default number of builders is two; the queue passes the project kind to the plan check; stale lines
  in `docs/FLOW.md` and in the learn module's own description are corrected.

## What the lessons trace found that stays with the owner or a real run

Written into the README's last section, not built: running the practice task twice from a clean copy; the second model
tool's own sandbox and network settings; where the approval key lives; GitHub's own limit on statuses per version.
