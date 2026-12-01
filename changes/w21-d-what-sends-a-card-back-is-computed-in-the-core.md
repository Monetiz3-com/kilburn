Which commit took a path away (`removed`) and where a task landed (`landing`) move from scripts/planning/staleness.py into
the core, beside `codemap.gone_names`, which decides from them whether a landed spec is sent back to the spec step with its
approvals void. The planning package keeps what only reports (the commits that touched a task's files since its spec, the
sentence for the builder and the reviewer). A move: no behaviour changes, and the tests that took the commit away or the
landing out still fail where they failed.
