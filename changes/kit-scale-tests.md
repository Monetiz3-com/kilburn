### Added
- Scale test (FK-506): two runner processes with 20 builders each land 200 tasks from one store with no task
  claimed twice and no double landing, on SQLite and on Postgres (the CI postgres job runs it).
