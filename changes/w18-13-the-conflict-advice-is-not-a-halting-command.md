The merge job answered a conflict with main by telling the builder to rebase onto main. A plain push after a rebase is
rejected, the next step is a force-push, and the hook halts the whole team for that. The refusal now says to merge
origin/main into the branch and push, which the hook allows; force-pushing stays barred.
