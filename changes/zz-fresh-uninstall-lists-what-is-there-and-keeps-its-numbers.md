`factory fresh uninstall` lists only what is there now and what the kit's own record says it made, in a fixed order
whose numbers do not move when another item is undone. The skills are one item with one undo; the folders the kit made
whole (`.factory/runs`, `work` and the rest) go with what is in them, so the undo no longer stops at "Directory not
empty"; the empty `.factory/` folder and the kit's own lines in `.git/info/exclude` are listed and undone. Your records
of what you approved (a count and a size), the open cards and the task branches on GitHub are listed with a command
printed and are never removed by the kit; the protection is called set by the kit, with its date, only when the kit's
own record says so (`protect --apply` now writes it). `.factory/runner-id` is among the kit's ignored files. GitHub is
read with the runner's token; without one the list says it was not looked at.
