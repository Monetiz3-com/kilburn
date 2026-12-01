The cut-over's check for a project's own timed merge process now lists the workflows from what main holds, not from the
folder on disk, so a workflow that is on main and missing from this checkout (or renamed on main) still holds the
cut-over's first two steps. The message tells the owner that turning a workflow off in the host's settings is not
enough: it must be removed from main, or lose its schedule there.
