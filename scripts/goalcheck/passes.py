"""The machine's pass for the goal check: for each wave that names one and has landed, run its journey and control once
on the delivered version, decide (`sfk.goal`) and record. `verified` and `failed` stand for their sha; `awaiting
evidence` is tried again after RETRY_MINUTES. Never in the queue's pass."""

from datetime import timedelta

from sfk import goal
from sfk.common import git, now

from . import delivered, goalread, records, runs

RETRY_MINUTES = 30
SEEN = {}  # (project, wave) -> the tip of main it was last looked at on (a delivery needs a landing: main moves)


def stands(got):
    """True when a record settles its sha: it verified or failed, or it waited for evidence only a moment ago."""
    if not got:
        return False
    if got.get('state') in ('verified', 'failed'):
        return True
    try:
        return now() - now().__class__.fromisoformat(got['at'].replace('Z', '+00:00')) < timedelta(
            minutes=RETRY_MINUTES
        )
    except (KeyError, ValueError, AttributeError):
        return False


def pass_once(gh, cfg, root, out=print):
    from reporting import report_wave

    lines = []
    for name in report_wave.wave_names(root, cfg):
        asked = goalread.block(root, cfg, name)
        tip = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main'], check=False).stdout.strip()
        if not asked or SEEN.get((str(root), name)) == tip:  # main has not moved since this wave was last looked at
            continue
        last = records.latest(root, name)  # a wave that settled and has seen no landing since asks GitHub nothing
        if last and stands(records.read_current(root, name, last)) and not delivered.landed_since(root, cfg, last):
            SEEN[(str(root), name)] = tip
            continue
        sha = report_wave.build(root, cfg, gh, name, measured=False, why={})[
            'delivered'
        ]  # the report's waiting reasons are not needed
        SEEN[(str(root), name)] = tip
        got = records.read_current(root, name, sha) if sha else None
        if not sha or stands(got):
            if got and got.get('state') in ('verified', 'failed'):
                records.settle(root, name, sha)
            continue
        env = asked['environment']
        journey, control = (runs.observe(root, cfg, sha, asked[k], env) for k in ('journey', 'control'))
        state, why = goal.state(journey, control, asked['expects'])
        records.write(
            root,
            name,
            sha,
            {
                'state': state,
                'why': why,
                'environment': env,
                'journey': journey,
                'control': control,
                'at': now().isoformat(),
            },
        )
        if state != 'awaiting evidence':
            records.settle(root, name, sha)
        lines.append('goal check of %s at %s: %s%s' % (name, sha[:12], state, ': ' + why if why else ''))
    for x in lines:
        out(x)
    return lines
