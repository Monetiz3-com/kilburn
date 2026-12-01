### Removed
- The store runner: `sfk/fleet.py`, `run --agents N [--hours H]` and `run --resume RUN [--extend-hours H]`, with
  `tests/test_fleet.py`. The agreed process runs on cards, the runner and the machine; nothing of it reached this
  module. (`run`, `run --once` and `run --card N` stay.)
- The store's command line: `sfk/cli_store.py` and every command it carried (`db`, `mirror`, `digest`, `stats`,
  `heartbeat`, `next`, `claim`, `order`, `renew`, `release`, `submit`, `unpark`, `drop`, `split`, `park`, `task`,
  `announce`, `assign`, `note`, `answer`, `notes`, `board`, `reminder`, `reap`), the relay's `store` operation and the
  client's `store` command, with the tests that existed only for them. The store itself (`sfk/store.py`) stays: the
  monitor writes to it.
- The three old skills `skills/build.md`, `skills/lead.md` and `skills/review.md`: they taught the claim and board
  commands above. The flow skills in `skills/flow/` are the ones the process reads.
- `sfk/mirror.py` and `tests/test_mirror.py`: it copied `Task:` trailers and labelled issues into the store, for the
  claim commands above.
- `sfk/digest.py`: the owner digest of the store's parked tasks, disagreements and questions. The daily message is
  `factory summary`, which reads GitHub and main.
- `sfk/report.py` and `tests/test_report.py`: the store's activity report (`stats --html`). The measures of a wave are
  `factory report --wave N`, from GitHub and main.
- `sfk/pgstore.py`, the Postgres backend of the store, with the Postgres variants of the store and scale tests and
  the `FACTORY_DATABASE_URL` switch in `store.connect`: the store is the one SQLite file under `.factory/`. (The CI
  job named `postgres` has nothing left to run; a person removes it, workflows are not touched here.)
- The coordination store itself: `sfk/store.py`, `monitor.watch_notes` and the runner's check for `.factory/factory.db`,
  with `tests/test_store.py`, `tests/test_scale.py` and `tests/scale_worker.py`. After the commands above nothing created
  it or wrote to it, so nothing read could ever be found. The settings only it read (`wip_cap`, `store_limits`,
  `require_manifest`) are gone too; a config that still names them is not refused (unknown keys are ignored). The
  relay note in an agent's prompt no longer names a `store` command, and a test keeps it to commands the client has.
