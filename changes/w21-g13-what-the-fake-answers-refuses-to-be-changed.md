Every read of the in-memory GitHub the tests use now answers with something that refuses to be changed, so a test that
changes what it read (a copy, which the next read does not show) fails at that line instead of testing nothing. The
fake's own helpers for merging and pushing now change what it holds, and the walk's step that takes back the planning
side's review now does so in the store: the merge job's refusal in that step is tested for the first time.
