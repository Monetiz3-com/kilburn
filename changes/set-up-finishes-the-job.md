### Added
- Set-up finishes what it starts. It also asks, in plain words: the machine's own identity (the account or app that
  lands work), whether the repository belongs to an organisation, the command that fetches a secret when a service is
  named, the command that sends the daily summary, and the page's address. A missing answer is asked for, never guessed.
- With the machine chosen, set-up derives and says it: the machine lands changes (`merge_mode: job`) and the owner's
  approval comes from the records (`approval_source: records`). The machine reads the account names from the committed
  settings, so set-up refuses to keep them only on this computer in that case.
- At the end set-up creates the labels and the status page issue, writes the issue's number into the settings, opens one
  pull request with the builder account holding every file it wrote (`scripts/sfk/publish.py`), and prints what is left
  for the owner as numbered steps, each one sentence: an organisation administrator, tokens not set here, the landing
  identity, service secrets, and reading and merging the pull request. A second run opens no second pull request and
  makes no second page issue.
- A settings pull request that was merged does not stop a later set-up run from opening a new one; one still open
  gets the changed files from a later run. The status page issue's number is written to the local settings as soon as
  the issue exists, so a failure further on never makes a second page issue.
- Set-up asks for the login the runner acts as (default: the login signed in on this computer) and writes it as
  `accounts.runner`; it refuses to finish without it. The status page reads each card's state through that account, so
  without it an owner's item had a blank reason. A card parked or sent to a person now always shows its reason in
  words, taken from its own state when the decision carries none.
