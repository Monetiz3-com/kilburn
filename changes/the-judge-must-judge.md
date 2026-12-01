### Changed
- Grading a spec runs the task's judging command (`accept`): it must fail now, and with every other added test swapped
  for one that passes it must still fail, so a command such as `true`, or one that skips a test the spec adds, is
  refused and the test it does not run is named.
- A test that loads code with a name put together at run time (joined, formatted, or held in a variable) is refused
  like a plain import, with its line.
- Set-up on the machine path writes the hidden-check folder (`hidden_checks_dir`), so hidden checks are on there.
- The spec skill says the judging command runs every added test.
- At build time every acceptance test the task added is run by the acceptance test command and must pass, whatever the
  manifest's own judging command says: the judging command is extra, never the only judge. A re-cut that narrows a
  task now retires the wide test by name and deletes it.

### Tests
- `tests/test_attacks.py` holds the attacks of build wave 11, driven through the real entry; H2's five are in it.

Round two: the tests a build must pass are the ones its landed spec added, read from the spec's commit on main, not
guessed from a folder name. A spec that adds an acceptance test outside its own task's acceptance folder is refused,
and the message says where the test must go.

Round four: the tests a build must pass are read from every landed spec commit of the task, the first spec and a
re-cut that narrowed it (the wide tests a re-cut deletes are no longer there). Without that, the build of a re-cut task
ran no added test.

Round five (wave 16): a judging command with another way to pass (`||`, `;`, `|`, a background `&`) is refused when the
spec is graded, with the sentence that says to join the tests with `&&` only.
The judging command's quoted inner shell (`sh -c '...'`) is read for another way to pass the same way.
