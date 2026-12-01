While observing, the merge job now looks for secrets in the change itself on both ways the checks run (on the runner
and on the machine), so a change with a secret is never said "would have passed" and always raises the owner's item,
even when the grade failed for another reason.
