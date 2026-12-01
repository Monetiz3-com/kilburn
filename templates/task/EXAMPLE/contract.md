# EXAMPLE: export the monthly report as CSV

Copy this folder to `docs/tasks/<id>/` and rename `EXAMPLE` to the task id. The spec task `<id>.s` lands this
manifest, this contract and the acceptance tests, which must fail until the behaviour task `<id>` lands.

## Promise

`report.export_csv(month)` returns the month's rows as CSV with a header line.

## Fields of task.json

| Field | Meaning |
|---|---|
| `id` | The task id; the folder name. The suffixes `.s` (spec task), `.0` (interface task), `.r` (re-cut), `.p` (plan change) and `.l` (lessons) are reserved. |
| `parent` | The parent task id, or empty for a root task. |
| `kind` | `spec`, `interface`, `behaviour` or `fix`. |
| `paths` | Globs the task may change (`**` spans folders). Acceptance paths, `docs/tasks/**`, `.factory/**`, `.github/**` and the kit are never changeable by behaviour or fix tasks. |
| `accept` | The command that must pass on main once the task lands; it reruns on every later merge. |
| `risk` | Risk labels (see the risk table). Unknown labels count as security. |
| `depends` | Task ids that must be landed before this one may merge. |
