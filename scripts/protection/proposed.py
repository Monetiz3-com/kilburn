"""The owners file `protect` proposes: the branch it is proposed on, and why the merge loop does not run its pull
request. It words and names; nothing in it decides."""

PROPOSAL = 'factory/owners-file'  # the branch the owners file is proposed on


def not_run_words(pr):
    """Why the loop does not run a pull request it did not open as a card: the owners file `protect` proposed is the
    factory's own and the owner merges it; any other is not the factory's."""
    if str((pr.get('head') or {}).get('ref', '')) == PROPOSAL:
        return 'it is the owners file that `protect` proposed: merge it yourself, the loop does not'
    return 'not created by the factory'
