### Changed
- Install never touches an existing instruction file without the recorded opening decision, whatever settings file
  exists: an older kit's settings file, or one that says anything but `project: new`, no longer lets it write the map.
  The set-up skill and the README say: set-up first, then install.
- The owner is a name they approve under on the approval page, not a GitHub login. Set-up asks "what name will you
  approve under?", offers `owner`, refuses an empty list (nobody could approve), and refuses a name that is the login of
  an account the AIs use, with the sentence that says why and what to give instead, even when the owner's own GitHub login
  is one of those accounts. An older settings file whose owner is an agent account gets the same sentence and the same
  question, never a dead end. An agent's account is never the owner, by records as by reviews (the config check, the
  record reader and the merge job all refuse it).
- Set-up asks for the command that formats files (found in the project's own files where it can: prettier, biome, ruff,
  black) and runs it over every file it writes, the settings file included, before anything is committed. A formatter
  that does not run refuses the set-up in words and leaves nothing written. The agents' finishing instructions run it
  before every push (`format_cmd`).
- Set-up finds what it can and shows it for a yes: the test command (from `package.json`, a Makefile, `go.mod`, Cargo,
  pytest settings), the old merge queue's label and workflow (from the project's workflows), the formatter. What it
  cannot find it asks in plain words: the old queue's label and workflow, the old status documents. No message tells the
  owner to edit the settings file, and a test fails if one does.
- A pointer line to the page goes only into the status documents the owner names at set-up (`status_docs`, none by
  default), never into one the project's own check protects (`frozen_docs`), and the owner sees the list first; the merge
  job allows a pointer only in a named document.
- The project's id pattern applies to the ids in the plan only: the kit's task ids stay card numbers. Requirement lines
  are read only inside the factory's marked section of the PRD (`<!-- factory-requirements:begin -->` to `:end -->`), so the
  project's own numbered lists are never mistaken for requirements; a PRD with no marked section is refused with the
  fix. The page shows the project's own id beside the card number.
- Only files named `wave-<n>.json` (or `w<n>.json`) in the plan folder are wave files: the as-is findings no longer fail
  the plan check or open cards.
- `doctor` sees an older set of the kit's skills in every folder a model tool reads (the project's own and the user's),
  and the closing list of set-up holds no empty variable name.

### Tests
- `tests/test_attacks_adopt.py` holds the wave 14 items for set-up, install and the plan (AD1 to AD8).
- The command line puts the project's id pattern on the plan's ids only, never on the kit's own task ids (card
  numbers); every file adopt writes (its as-is file and the settings it proposes) goes through the project's formatter.
- Every file the factory writes goes through the project's formatter: also the pointer lines of a plan change and the
  lessons proposals; a formatter that does not run opens nothing and says so. The settings file in the set-up pull
  request is formatted too, and a test now fails if that is removed.
- The summary and the printed wave report name a card by the project's own id (and the report's title) before its card
  number, for what landed, what waits and what is stuck.
- On an existing project set-up also finds and asks what the old process is made of: the logins its agents use (bot
  commit authors), the names of its status checks (its workflows), the documents its own checks protect and how its own
  ids look (a pattern, refused with an example when it is not one). The cut-over says "run set-up again, it asks" for
  what is missing, and adopt says that no builder account is set when it cannot open the settings pull request.
  Not done: the account the old queue lands with is not asked (it is not a setting the cut-over reads).
- Shortening, no behaviour change: the questions an existing project adds are one function (`ask_existing`), the yes/no
  check is one constant and the doctor's problem line is one helper (`words.problem`).
- One helper (`common.format_file`) runs the project's formatter over any file the factory writes, set-up and adopt
  and plan and lessons alike, with one sentence when it does not run. The old checks set-up offers are the workflows'
  job names, which is what GitHub's branch protection calls its required checks. The summary's own line about a missing
  page address is plain words and a test says so, and the summary names a card by the wave id the page reads from the
  card itself.
- The cut-over's step "the old checks are switched off" reads GitHub's own list: any required check that is not one of
  the factory's counts as an old check still on, whatever the old workflows seem to say (a matrix job has a check for
  each case, a job with a comment after its name is still a job).
- The `old_checks` setting and its set-up question are gone: nothing that decides read them, because the cut-over
  reads the branch protection itself (an owner loses nothing). The factory's own list of check names is one function
  (`flow.own_checks`) used by the protection that set-up applies and by the cut-over, so the two cannot drift.
