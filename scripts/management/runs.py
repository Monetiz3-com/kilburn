"""A named record of every agent run. A run is `<project>/<card>/<role>/<side>-<tool>/try<n>`. It is written
twice: when it starts (`.factory/runs/<card>/<run>/run.json`, with no end) and when it ends (the same file, with its
result, tokens and minutes), and the end is also one comment on the card, `Factory run: <name> <result> <tokens> tokens
<minutes> min`, written by the runner's account, so the roster is rebuilt from GitHub when the computer's records are
gone. A run cut off in the middle leaves a record with no end and no comment: it is read as "ended without a result".
The old `Factory use:` comment (use.py) is not touched: its reader needs it as it is."""

import json
import os
import re
from pathlib import Path

from hostos import textio

from sfk import __version__, leftovers
from sfk.common import fmt, now

LINE = re.compile(r'^Factory run: (\S+) (\S+) (\d+) tokens (\d+(?:\.\d+)?) min(?: level (quick|standard|strongest))?$')
NONE = 'ended without a result'  # what a run with no end is called


def name(project, card, role, side, tool, attempt):
    return '/'.join((str(project), str(card), role, '%s-%s' % (side, tool), 'try%d' % attempt))


def attempt_of(comments, role, me):
    """The number of this role's next try on the card: one more than the runs it already ended there (from the
    runner's own `Factory run:` comments, which outlast any file on this computer)."""
    return 1 + sum(r['name'].split('/')[-3] == role for r in ended(comments, me))


def _file(root, card, run_name):
    return Path(root) / '.factory' / 'runs' / str(card) / '-'.join(run_name.split('/')[-3:]) / 'run.json'


def _write(path, rec):
    """Atomic, and never a reason for an agent not to run."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix('.tmp')
        textio.write_text(tmp, json.dumps(rec, sort_keys=True))
        os.replace(tmp, path)
    except OSError:
        pass


def start(root, cfg, card, role, side, tool, attempt, level='', inbox=''):
    """Write the record of a run that is about to start; returns it (to hand to `finish`)."""
    project = cfg.get('repo') or Path(root).name
    rec = {
        'name': name(project, card, role, side, tool, attempt),
        'project': project,
        'card': card,
        'role': role,
        'side': side,
        'tool': tool,
        'attempt': attempt,
        'started': fmt(now()),
        'finished': '',
        'result': '',
        'tokens': 0,
        'minutes': 0.0,
        'level': level,  # quick, standard or strongest: the model level the job named (empty: it named none)
        'kit': __version__,  # the version of the kit that wrote it: a record is read by the rules of its day
        'inbox': inbox,  # `inbox/<n>`: the owner's inbox item the run came from (the card's record names it)
    }
    path = _file(root, card, rec['name'])
    _write(path, rec)
    leftovers.record('run', rec['name'])  # a runner that dies leaves it: the next one finds the run unfinished
    return dict(rec, path=str(path))


def finish(run, result, tokens=None, minutes=0.0):
    """Write the end of a run; returns the line to leave on its card ('' for a run that ended already)."""
    if run['finished']:
        return ''
    run.update(finished=fmt(now()), result=result, tokens=tokens or 0, minutes=round(minutes, 1))
    rec = {k: v for k, v in run.items() if k != 'path'}
    _write(Path(run['path']), rec)
    leftovers.forget('run', run['name'])
    line = 'Factory run: %s %s %d tokens %.1f min' % (rec['name'], result, rec['tokens'], rec['minutes'])
    return line + (' level ' + rec['level'] if rec.get('level') else '')


def read(root, card):
    """The records of a card on this computer, oldest first (a run with no end has `finished` empty)."""
    out = []
    for p in sorted((Path(root) / '.factory' / 'runs' / str(card)).glob('*/run.json')):
        try:
            out.append(json.loads(p.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda r: r.get('started', ''))


def ended(comments, me):
    """[{name, result, tokens, minutes}] from the runner's `Factory run:` comments on a card, oldest first."""
    out = []
    for c in comments:
        m = LINE.match((c.get('body') or '').strip())
        if m and (c.get('user') or {}).get('login') == me:
            out.append({'name': m[1], 'result': m[2], 'tokens': int(m[3]), 'minutes': float(m[4]), 'level': m[5] or ''})
    return out
