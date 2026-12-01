### Added
- `factory page` is the one writer of the status page. It computes every open card with the same facts and decision
  the loop uses (the manifest on main and carried approvals included), adds what landed from `Task:` lines on main,
  and writes `.factory/page.json` and the page body. The body starts with the main version it read, lists what waits
  for the owner first (so a cut loses the least important lines), then each card with who holds it, attempts used, any
  wait with its reason, and the class of its checks (`hosted`, `machine`, both or `none`). It writes only when the
  content changed. The issue is named by `page_issue` in the config on main.
- A card labelled `stage/done` with no `Task:` line on main is no longer shown as done.

### Changed
- `factory health --post` writes the same page. The pinned "factory-health" issue found by its author is no longer
  used; set `page_issue`. `healthpost.py` is replaced by `page.py`.
