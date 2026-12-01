# Build wave 6: the machine and the release

This is a plan, as of 25 November 2026, for wave 6 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

Steps 8, 12 and 12b of the [Master PRD](PRD.md). The same rules as [wave 2](BUILD-W2.md): test first, standard library
only, every subprocess through `common.run`, fail closed, settings that judge a change read from main, one change
note, all three checks clean before the commit. A task may be adjusted when the wave before it lands; the coordinator
edits this file, not the builder.

Nothing in this wave can be run in a real cloud account from here. Each task is tested with a stand-in, and the two
files that describe the cloud set-up say at the top that they have not yet been run for real.

Setting names used throughout this wave, as the set-up questions write them: `staging_cmd`, `verify_cmd`,
`production_cmd`, `services` (each with `name`, `for`, `environment`, `secret`, `check`), and `checks_on` with the
values `runner` or `machine`.

## T21. The machine as a loop that knows when it is idle

- **Why:** the machine must cost nothing while there is nothing to do.
- **What:** `factory machine --loop` runs a pass, waits the interval in config, and runs again. When a set number of
  minutes pass with nothing open to grade, nothing to land, no new record and no release running, it exits with a
  result that says idle, so whatever started it can switch the machine off. Passes never overlap (the lock of T5). All
  state is on GitHub and in the record store, so a machine that was switched off mid-pass picks up where GitHub shows
  it was.
- **Where:** `scripts/sfk/mergejob.py` or a small `machine.py`.
- **Done when:** with work waiting it does not exit; with none for the set time it exits idle; a pass interrupted
  after grading and before landing lands on the next start and grades nothing twice.
- **Not building:** switching the machine on.

## T22. Staging: main is released and verified after every landing

- **Why:** done means working in staging, not merged.
- **What:** after a landing, the machine runs the staging command and then the verify command from config on main, for
  that exact main version, with only the staging secrets in the environment. It records the result on that version:
  verified or failed. A failed staging pauses further landings, shows on the page as the first item, and is cleared
  only by a later version that verifies. A version is released at most once.
- **Where:** a new `scripts/sfk/release.py`; the machine pass.
- **Done when:** a landing with a passing verify is marked verified; a failing one pauses the next landing and is on
  the page; the staging environment holds no production secret name; nothing is released twice.
- **Not building:** the commands themselves (the project supplies them at set-up).

## T23. Production: the owner promotes, and a failed check rolls back

- **Why:** the owner decides what reaches production, and a bad release must undo itself when that is safe.
- **What:** the `prod` branch moves only forward, only to a version verified in staging, and only on the owner's
  promote record for that exact version. The machine runs the production command, then verify, with only the
  production secrets. If verify fails, it rolls back by itself (the branch and the rollback command) only when the
  release is recent (minutes in config) and no task in the released range is marked as changing data; otherwise it
  stops and the page offers the owner a plain choice. A version that was rolled back needs a new record to be promoted
  again.
- **Where:** `scripts/sfk/release.py`, `tasks.py` (the `data_change` field), `page.py`.
- **Done when:** a promote record for an unverified version is refused; a failed verify with no data change rolls back
  and says so on the page; one with a data change does not roll back and asks; `prod` is never moved backwards except
  by that rollback.
- **Not building:** database migrations or their undo.

## T24. Secrets and outside services

- **Why:** the factory must connect to the project's services without a secret ever passing through a chat, a file in
  the repository or an agent.
- **What:** a `services` list in config: for each, a name, what it is for, which environment it serves, the name of
  its secret, and a command that checks the connection. A `secret_cmd` on main fetches a secret by name on the
  machine. `doctor` runs each check with the secret in the environment and reports connected or not, never the value,
  and its output is scanned before it is printed. No agent run is given any of these names or values. Set-up never
  asks for a secret: it prints the one command the owner runs in their own terminal to store it.
- **Where:** `scripts/sfk/setup.py` (`doctor`), `release.py`, `agents.py` (the environment an agent gets),
  `common.py`.
- **Done when:** a check that prints its secret has it withheld; an agent environment contains no service secret name;
  a service marked for production is absent from the staging environment; a missing secret is reported by name, not by
  value.
- **Not building:** any provider's own tooling.

## T25. The cloud template

- **Why:** the owner sets the machine up in their existing cloud account once, with one file.
- **What:** `cloud/machine.json`, one template for the largest common provider, and `docs/MACHINE.md` in plain words:
  one machine with no way in from the network; its role (read its own secrets, read the record store, write the page);
  a staging role and a production role used only by the release step; the approval function with a role that can only
  write records and read the page data; the page behind the sign-in; a timer that switches the machine on and the idle
  exit that switches it off. A test reads the template and refuses: any rule that lets traffic in, a function role
  that can do more than write records and read the page, a machine role that holds a release permission directly.
- **Where:** `cloud/`, `docs/MACHINE.md`, `tests/test_cloud_template.py`.
- **Done when:** each refusal above has a test that fails on a deliberately wrong template; both files say at the top
  that they have not been run in a real account.
- **Not building:** a second provider, or a new cloud account.
