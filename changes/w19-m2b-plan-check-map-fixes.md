The plan check's use of the code map is mended after review. A task that creates new files may list them under
`creates`; a listed path whose folder exists passes and is shown as "matches nothing yet", and any other path that
matches no file is still refused. A generated, vendored or oversize file a task names counts at its full size. One
task the reader cannot answer for no longer hides another task's refusal. The map is asked for in the project's own
checkout even when the plan is checked in a temporary copy, so each check reuses the map instead of building a cold
one.
A `creates` that is not a list of paths the task also names is refused.
