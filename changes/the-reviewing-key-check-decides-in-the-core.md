What an answer from GitHub means for the reviewing key is now decided in the core (`sfk/accounts.py`): only a 403 in
GitHub's own words, "not accessible" and no rate limit, counts as the key being refused; any other error proves nothing
and no agent starts. The package makes the tries (read, make a branch, write on the page, post a status, each probe
that went through undone) and hands back what happened, with no verdict. A test now takes that decision out of the core
and shows the refusal and the rate limit are no longer told apart. Nothing a project runs changes.
