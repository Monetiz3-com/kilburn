### Tests
- The stand-in for GitHub that the tests use gave an issue and a pull request the same number and closed both together,
  which hid a lost reply when a change was opened. It now numbers both from one sequence, answers for a pull request
  through its number as an issue, and closes only what has the number given. Two tests that read the old numbers (the
  first plan change is card 1 and pull request 2) were updated.
