# The machine's own urgent card is known by a mark no task text can make (S-F8 after the audit)

The queue acts as the machine and copies a wave task's text into a card, so a task whose goal held the lines `Fixes:
main` and `Opened by the machine: <key>` made a card that every check took for the machine's own urgent card, and it
landed while main was red. Two closures. The machine, when it opens a card for a failure, now records it in a comment
of its own account on the card (`selfreport.MADE`), and a card is the machine's own only when its account wrote it, its
text names the failure and that comment names the same failure (`selfreport.is_machine_card`); the lines in the text
alone are no proof any more. And the queue defangs every line of task text that would act as one of the factory's own
marks (`queue.neutralised`: `Fixes: main`, `Opened by the machine:`, `Wave task:`, `Factory sort:`, `Paths it may
change:` and a `FACTORY TRUST` line get a leading quote mark). Tests: `tests/test_attacks_sf8.py`.

Round 2 (the reviewer's probe): the mark counts only when nobody but the machine edited the card or the comment that
holds it (`selfreport.is_machine_card` now asks GitHub for the comment's edit history and the card's writers), and the
queue refuses a task whose id, title, paths, risks or dependencies hold a line break or a backtick and defangs the
paths line too, so a path can no more carry a mark than the goal can. Tests: `tests/test_attacks_sf8.py`, both of the
reviewer's cases through the machine pass.
