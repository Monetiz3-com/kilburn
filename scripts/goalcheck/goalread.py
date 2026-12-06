"""What a wave's file asks of the goal check (`goal_check`: `journey`, `control`, `expects`, and an optional
`environment`, `checkout` by default) and what the report and the page say of it. They read the record of the CURRENT
delivered sha only: a `verified` for an older sha never shows after a newer landing."""

from sfk import limits

from . import records


def block(root, cfg, name):
    """The wave's `goal_check` block when it is valid, else None (a wave that names none is not checked)."""
    raw = limits.wave_file(root, cfg, 'refs/remotes/origin/' + cfg['main'], name).get('goal_check')
    if not isinstance(raw, dict):
        return None
    got = {k: raw.get(k) for k in ('journey', 'control')}
    if not all(isinstance(v, str) and v.strip() for v in got.values()):
        return None
    expects = raw.get('expects')
    if not isinstance(expects, int) or isinstance(expects, bool) or expects < 1:
        return None
    return dict(got, expects=expects, environment=str(raw.get('environment') or 'checkout'))


def line(root, cfg, name, sha):
    """The goal check's state for the report and the page, or None when the wave names no check. `sha` is the wave's
    delivered version now ('' while it is not delivered)."""
    if block(root, cfg, name) is None:
        return None
    if not sha:
        return 'awaiting evidence: the wave is not delivered yet'
    got = records.read_current(root, name, sha)
    if not got:
        return 'awaiting evidence: not run on %s yet' % sha[:12]
    said = got.get('why') or ''
    return got.get('state', 'awaiting evidence') + (': ' + said if said else '')


def disagreement(check, verdict):
    """Plain words when the independent check and the wave's own measure disagree, else ''. `check` is the check's line
    (None when the wave names none), `verdict` the measure's `met`, `missed` or `unknown` (None when it names none)."""
    state = (check or '').split(':')[0]
    if state == 'verified' and verdict in ('missed', 'unknown'):
        return 'the check verified the journey; the measure %s' % (
            'missed its target' if verdict == 'missed' else 'could not be judged against its target'
        )
    if state == 'failed' and verdict == 'met':
        return 'the check failed the journey; the measure met its target'
    return ''
