- Set-up, install and the interview move out of the core into a package of their own beside it: `scripts/onboarding/`
  holds `wizard.py`, `setup.py` and `install.py`. What the deciding code reads from them stays in the core, in the
  module that reads it (the ignore list and the map marker in `plan.py`, the branch protection and who lands as main
  says in `mergejob.py`, the labels in `publish.py`, the test command it finds in `gates.py`, the lessons template in
  `learn.py`). The core's ceiling falls to 19,900 lines; the new package has its own.
