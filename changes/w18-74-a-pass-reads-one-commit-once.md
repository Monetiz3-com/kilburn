A pass of the page, the runner or the merge job now reads what one commit holds once: the settings, the plan and the
manifests of main were read from git over a hundred times in one pass. The memo belongs to the pass and is dropped at
its end, a ref is resolved to its commit before a read, and a fetch makes the refs resolve again, so a pass after main
moved reads the new settings. Fewer git processes means a faster pass for every owner.
