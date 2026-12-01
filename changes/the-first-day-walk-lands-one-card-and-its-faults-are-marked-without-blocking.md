### Added
- The walk of the first day now takes one card from the plan to a landing through the real command line, on the clean
  small project: the plan checked by the second account, the owner's typed approvals, a spec and a build each written,
  checked and landed by the checks machine, with a scripted agent behind `claude` and `codex` on the path. The walk's
  `gh` hands an agent's pull request and review to the GitHub double over a socket the running command serves.
- A fault the walks know of is marked `known_fault('reason')`: the test passes whether the fault is there or fixed, and
  `python3 tests/firstday_marks.py` prints the table of marks and whether each still fails. A mark whose test passes is
  stale: remove it.
- The closing lines of an upload (`tests/push.py`) say how many first-day known faults stand and which marks are stale.
- `python3 tests/firstday_marks.py --strict` exits 1 when any mark stands, still failing or stale, and says "N
  first-day faults are still marked: ..."; a test holds that a release commit carries no `known_fault` mark.
- The walk's socket for an agent's `gh` is in a short folder of its own, so a deep temp folder (an upload's fast set)
  no longer stops a walk; the case of a Codex-reviewed card is marked: set-up refuses Codex for a project with no sign
  of a cloud and says to answer a question it never asks.
- A walk runs with none of the kit's cloud tools on its path (what the project may reach then depends on the walk and
  not on the machine); a walk with a stand-in cloud tool is its own case.
- A card of one family, Codex, whose stand-in shows no guard line: its review is not counted and nothing lands.
- The same one-family Codex card lands when its stand-in runs the hook of its own folder and says what it runs, and
  the default arrangement set up from a Codex chat is walked: the plan is checked by Claude and lands.
