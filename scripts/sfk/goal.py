"""The verdict of a wave's goal check: `verified`, `failed` or `awaiting evidence`, from the facts of the goal's journey
and of its deliberately wrong control on the delivered version (`goalcheck.runs.observe`)."""


def state(journey, control, expects):
    """(state, why). A command that did not run leaves the goal `awaiting evidence`. `failed`: the journey printed fewer
    distinct observation labels than `expects`, any observation says FAIL, the journey's exit is not zero, or the
    control was not seen wrong (an observer that cannot tell a wrong version from a right one proves nothing). Else
    `verified`."""
    for name, got in (('journey', journey), ('control', control)):
        if not got.get('ran'):
            return 'awaiting evidence', 'the %s did not run: %s' % (name, got.get('why') or 'no reason given')
    labels = {label for label, _ in journey['lines']}
    if len(labels) < expects:
        said = 'the journey printed %d of the %d observations it must (each line starts with its own label)'
        return 'failed', said % (len(labels), expects)
    if bad := [label for label, said in journey['lines'] if said == 'FAIL']:
        return 'failed', 'the journey observed %s wrong' % ', '.join(sorted(set(bad))[:3])
    if journey['exit'] != 0:
        return 'failed', 'the journey ended with exit %d' % journey['exit']
    if not any(said == 'FAIL' for _, said in control['lines']):
        return 'failed', 'the control was not seen wrong, so what the journey saw proves nothing'
    return 'verified', ''
