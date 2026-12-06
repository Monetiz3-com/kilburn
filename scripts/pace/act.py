"""What `factory pace` does: the owner asks for more or fewer agents, and is told what they asked, what runs now and
why not more. The ask is the owner's own record (written by the controls module, which refuses what it must); the budget
decides what runs, so what is said here is the budget's own sentence with the ask in it."""

import json
from datetime import timedelta
from pathlib import Path

from hostos import textio
from reporting import agentwords

from pace import choice
from sfk import budget, runner
from sfk.common import FactoryError, fmt, now

TOLD = '.factory/state/pace-told.json'  # which helps were said once (this computer's own, never a setting)
HELP = {
    'memory': 'Closing other programs on this computer frees memory, and then more agents can run.',
    'limit': 'An AI that used up its limit works again at %s: a faster pace helps after that.',
}


def number(what, base, least):
    """The number to ask for (or None for `auto`) from the word the owner gave; a refusal in words for anything else."""
    if what == 'auto':
        return None
    if what in ('faster', 'slower'):
        return base + 1 if what == 'faster' else max(least, base - 1)
    if what.isdigit() and 1 <= int(what) <= 32:
        return int(what)
    raise FactoryError('That is not a pace: say faster, slower, auto, or a number of agents from 1 to 32')


def told(root, kind):
    """True when the help of this `kind` was said before; it is marked said by this call."""
    path = Path(root) / TOLD
    try:
        said = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        said = {}
    if said.get(kind):
        return True
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        textio.write_text(path, json.dumps(dict(said, **{kind: True})))
    except OSError:
        pass  # a help that cannot be marked is said again, which does no harm
    return False


def act(a, root, cfg, gh=None, out=print):
    """Show the pace (no word given), or ask for another and say what it comes to. Returns the exit status."""
    what = (a.words or ['show'])[0]
    held, least = choice.asked(cfg, root), max(1, int(cfg.get('agents_least') or 1))
    setting = max(1, int(cfg.get('parallel') or 1))
    base = held or setting
    new = held
    if what != 'show':
        new, reader = number(what, base, least), choice.controls()
        if reader is None:
            raise FactoryError('The owner controls are not here yet, so a pace cannot be asked for')
        reader.press(cfg, root, 'pace', ['auto' if new is None else str(new)], who=a.who, hours=a.hours)
        until = ' until %s' % runner.local_clock(fmt(now() + timedelta(hours=a.hours))) if a.hours and new else ''
        out('Pace set to %d%s.' % (new, until) if new else 'Pace back to the setting (parallel %d).' % setting)
        if what == 'faster':
            out('That adds one agent. To go further at once, say a number: "factory pace %d".' % (new + 3))
    h = budget.host(cfg, root)
    n, caps, _ = budget.capacity(cfg, h, None, new)
    out(agentwords.sentence(cfg, h, {'pace': new}))
    holds = runner.all_holds(gh, cfg, gh.login(), gh.issues(cfg['label'])) if gh else {}
    for side, hold in sorted(holds.items()):
        out('The %s waits on its limit until %s.' % (runner.side_names(cfg, side), runner.local_clock(hold['until'])))
    if new and n < new:  # asked for more than runs: say once what would help
        binding = min(('memory', 'cpus', 'disk'), key=lambda k: caps.get(k, 99))
        kind = 'limit' if holds else 'memory' if binding == 'memory' else ''
        if kind and not told(root, kind):
            out(HELP[kind] % runner.local_clock(min(h['until'] for h in holds.values())) if holds else HELP[kind])
    return 0
