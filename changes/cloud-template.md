### Added
- `cloud/machine.json` and `docs/MACHINE.md`: a template for the checks machine in the owner's own cloud account
  (one machine with no way in, its role, empty staging and production roles used only by the release step, private
  record and page stores, the approval function with a role that can only write records and read the page data, and a
  timer that switches the machine on). Neither file has been run in a real account; both say so at the top and name the
  settings to check on first use. `cloud/approve_lambda.py` is the thin cloud wrapper of the approval function.
  `tests/test_cloud_template.py` refuses a template with a rule that lets traffic in, a function role that can do
  more than write records and read the page data, or a machine role that holds a release permission directly.
