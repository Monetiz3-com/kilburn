# A small card with an acceptance test gets the review the merge job waits for

A small or urgent card whose spec carries an acceptance test used to wait for ever: the runner skipped the spec review
because the manifest looked short, while the merge job also asked that the pull request hold nothing but the manifest and
its contract, so it waited for a review the runner never started. One function, `flow.short_manifest`, now answers for both,
and it is given the files the pull request changes: a spec that holds anything beside the manifest and its contract gets
its review.
