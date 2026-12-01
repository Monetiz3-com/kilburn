# The first hour works for a practice owner who presses Enter where the guide says to

- The machine pass grades a practice project without a container wrapper (a real project still needs one): before, it
  refused every change and the page blamed the plan.
- The page prints, under a plan waiting for approval, the one line the owner copies, with the item the merge job reads
  (the pull request's number), not the card's.
- Set-up takes Enter on "where the logins are kept" as the committed config (the merge job reads them from main), and
  refuses the machine-only answer in plain words; Enter on "the account that lands work" is your own login in practice,
  and asks again in real work, where your own login may not land work.
- A publish that stops leaves nothing in the working copy, so the same answers work again and the later pull is not
  refused. The page issue is found again by its label.
- The old option of keeping the logins only on the computer is gone: set-up always lands through the merge job.

The first hour itself is a test (`tests/test_first_hour.py`): it follows the guide's Part 1 with the answers the guide
gives and Enter elsewhere through set-up, the merge of the settings, protect, install, the plan check and open, the
loops, the line the page prints (run through the real command) and the landing of the plan, up to the card of its
first task, and it names the step of the guide where it breaks. A practice project's machine pass has a second
refusal without a container wrapper (in the grade of a change): it too is for real work only.
