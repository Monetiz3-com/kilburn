### Changed
- Every problem `doctor` prints has three parts in plain words: what happened, what it means, what to do next
  (`scripts/sfk/words.py`). A setting's or variable's name follows in brackets and never leads: the settings that
  cannot be used, a missing GitHub tool, a token that logs in as the wrong account, a model tool that is not installed
  or cannot start, the account that lands work, and a job whose tool is missing.
- A park comment names the choices in words (drop it for now, accept a simpler version, allow more effort, or try
  again after a wait). The terminal form follows only when no page with buttons (`approve_url`) is set; with one, the
  comment points at the button. A choice that is no longer allowed is not offered: "more" is offered once per card.
- A reason is words: "the checks still fail (version ...)", and the reason no longer carries a terminal command.

### Added
- `doctor` runs each model tool once with a one-line prompt and a short time limit (`signin_timeout_seconds`, 60) and
  reports a tool that is installed and not signed in.
- One function, `flow.allowed_choices`, decides which choices a parked card has; the park comment, the page's buttons
  and the release refusals all use it, so "more effort" is never offered where it would be refused.
- The page's roadblocks and every set-up and doctor PROBLEM line (settings, tokens, model tools, isolation, branch
  protection, the owners file, outside services, skills, the proof of the gate, a project check that turned red, a
  settings pull request that could not be opened) are three plain sentences. Not owner-facing, so left as they were:
  the plan check and task lint (file and line for the planning side) and the records and fragments checks.
- `doctor` says its sign-in check sends each model tool one short test request.
