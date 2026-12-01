Set-up now finds an old merge queue that reacts to `github.event.label.name == 'x'` (either quote, either order) and
writes its label, so the cut-over's first step no longer reads as done with no queue named.
