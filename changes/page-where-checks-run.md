### Added
- Where the checks run on this computer, the runner's pass also writes the page and sends the daily summary, as the
  machine's pass does where they run in the cloud. Each pass of the runner and the machine leaves its time as a mark on the
  page issue (at most once a minute, each read only from its own account); a last run older than two intervals
  (`runner_interval_seconds`, `machine_wake_minutes`) is the page's first item: "nothing has been checked since <time>".
- A card waiting at the gate for checks that never arrive has a deadline (`gate_deadline_minutes`): after it the page shows
  the card with the reason in words.
- Each mark is believed only from its own account (`accounts.runner`, `accounts.merger`), whichever computes the page, so a
  page computed on the machine flags a runner that has stopped, and a runner that never ran once the machine has. A runner
  that has died cannot write its own staleness: in runner mode the page is written by that runner, so nothing says it is
  quiet until it runs again; the cloud machine's page is what shows it.
