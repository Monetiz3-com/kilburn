### Fixed
- A change whose merged tree would hold two names that differ only by letter case or accent form, at any folder level (`Docs/x` beside
  `docs/x`, or a folder `Src` beside `src`), is refused by the merge job in words, on every operating system and before
  any command of the change runs: a Mac keeps one of the two and its grade would read a tree GitHub does not hold. A pair
  main already holds is not a reason to refuse a change that adds none; `factory doctor` names it, as the plan check
  does. The one test for names that differ by case is `plan.folded`, used by the merge job and by `plan.case_clashes`.
