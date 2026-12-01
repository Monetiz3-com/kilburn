# Three faults an audit found in the wave 13 fixes

- A carried approval never beats a later decision of the owner's (S-F10). A hold on the current version always holds,
  whatever its time stamp says, and any later record of the owner's for the item, a hold, a drop or anything else,
  and whichever version it names, ends the carry of an earlier approval. A hold followed by a later approval still
  lets the change land. Tests: `tests/test_attacks_sf10.py`.
- The search exemption of the guard applies only to a part that is a search (S-F12). A compound command is split on
  `;`, `&&`, `||`, `|`, `&`, newlines, subshells and backticks, each part is judged on its own, and one part that
  reads a secret blocks all of it (`cat .env; grep e x` was allowed because the exemption blanked the first match
  anywhere). Tests: `tests/test_attacks_sf12.py`, each compound form through `hook.check`.
- The size ceiling is read from main (X1). A change may not edit its own judge: the size test fails when the ceiling in
  the working tree is higher than the one in `CONTRIBUTING.md` on `origin/main`; where main states none yet, the
  tree's own applies. Raising all three numbers together no longer passes. Tests: `tests/test_attacks_small.py`.
- A helper under the acceptance folder is never the task's code (S-F5). With broad task paths (`**`, `src/**` and
  `tests/**`) the new rule read `from tests.acceptance.T5 import helper` as the code the task builds; a file under
  `tests/acceptance/` is one the build may not write, so it is no task file whatever the paths say
  (`mergejob.is_task_file`). Test: `tests/test_attacks_sf5.py`, four path sets.
