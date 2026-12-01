"""The words every printing of the analysis carries: what it is, and how old. A model wrote it; it is orientation and
not evidence; the quoted lines are what to check. The label is one constant so that no path prints analysis text
without it, and the freshness words say how many landings ago it was written, or that it is stale."""

LABEL = 'Written by a model from commit %s; orientation, not evidence; the quoted lines are what to check'
STALE = 'stale: the files it describes changed since'


def freshness(commit, landings, fresh):
    """'written at <short>, N landings ago' while its files are as they were, else the stale words (which name no age
    that could be taken for a recent one)."""
    if not fresh:
        return STALE
    return 'written at %s, %d landing%s ago' % (commit[:12], landings, '' if landings == 1 else 's')


def labelled(text, commit, landings, fresh):
    """`text` of one paragraph with the label and the freshness words, as every path that prints it must: a stale one
    is given by the words alone, never its text (a planner is not handed what may no longer be true)."""
    head = '%s (%s)' % (LABEL % commit[:12], freshness(commit, landings, fresh))
    return head + ('\n' + text if fresh else '')
