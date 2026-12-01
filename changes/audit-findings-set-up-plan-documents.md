### Added
- No prompt of any role may name the hidden checks folder: the prompt is refused, whatever put the path there (a
  skill, a lesson, a card, a retry).
- The plan's refusals name a real line: a requirement that is gone names the line it had on main, and a wave that is
  too large names the first task over the limit.
- `factory flow-table --check` and `--write` run the named tests first, and a step is built only by the tests that
  passed; a named test that is red fails the check. `--no-run` skips the run (the whole suite already does).
- The README's last section lists the four things wave 11 left to a real run, and a test fails when an item a wave
  file leaves to a real run is not in that section.

### Changed
- The one function `plan.check_cfg` reads every setting the plan check needs, so the first-wave rule and the size
  limits hold on the command line, in the queue and in the merge job's grade of a plan. The merge job now reads the
  project kind and the task-size limit from main.
- A spec's judging command is held to more: its output must show a test result, and with every added test replaced
  by one that passes it must pass too, so a command that only checks that a file exists is refused.

### Tests
- `tests/test_attacks_audit.py` holds A19 to A23 and A25; `tests/test_flow_table.py` holds A26; `tests/test_documents.py`
  holds A24; the doctor test in `tests/test_setup.py` runs on a practice project (A27).
- Lines taken out to see each fail: A19 the refusal in `agents.prompt`; A20 the line number in the two messages; A21
  the "adds no acceptance test" refusal and the kind `maintenance`; A22 the merger account set-up writes; A23 the
  project kind `check_cfg` passes; A24 item 9 of the README's last section; A25 the result-line check and the
  everything-passes check; A26 the run of the named tests.
- The command the page prints for an owner on a computer with no buttons names the kit by `$KIT` (the guide's variable),
  so it runs from the project folder; a test runs it from another folder. A skill names the as-is file where the code
  keeps it, and a test holds the project paths the skills name against the code's own constants.
- The first-hour guide leads with the chat: after the installs and sign-ins the owner asks the planning tool to set up,
  and is asked only the owner's four questions (which repository, the approving name, practice or real, which two agents);
  the commands move to a second part. Two agent accounts are enough: the owner's own login lands the work, and a third
  account is for real mode and for a separate checks machine. The set-up skill now says the same split. The chat cannot
  run the owner's commands (the guard refuses them), so approving is one copied line.
- The owner's own login may land work in practice: `doctor` says so in words ("work is landed under your own login:
  practice only"). In real mode set-up and `doctor` refuse it, because the machine must never hold the owner's sign-in.
  The assistant the owner chats with acts as the owner and the factory's guard does not watch it: the guide says so,
  keeps the merge token out of its terminal, and the set-up and plan-intake skills tell it to hand the owner the line for
  approve-local, resume, release-card and cutover. Three helpers nothing needed (a review-source check, a time formatter, a wave-name
  wrapper) were removed to keep the code count level.
