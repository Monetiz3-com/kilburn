"""`factory summary`: the owner's one short message a day, at most twenty plain lines.

It reads what `page.py` computes (the landed task ids and every card with its blocker), says what landed since the
last summary, how many items wait for the owner with the page address (`page_address` in the config), and what is
stuck and why. Titles only, cleaned as the page cleans them and also withheld when they carry a secret. It is sent
once a day through `summary_cmd` (a command from config that reads the text on its input), and only when something
landed, something waits, or what is stuck changed. What it last sent is kept on the page issue, never in a file; with
no page issue nothing is sent.
"""

import re
import shlex
from datetime import datetime

from planning.idpattern import kept

from reporting import pagesays
from sfk import common, flow, leaks, marks, page
from sfk.common import FactoryError, fmt, now
from sfk.leaks import clean

SPEC_SUFFIXES = ('.s', '.0', '.r')
MAX_LINES = 20
LIST_MAX = 5
NO_READINGS = {'failing': [], 'ok': True}  # the summary does not use the health readings


MARK = '<!-- factory-summary '
SAID = set()  # what this run has already said once


def mark_comment(gh, cfg, root):
    """(issue number, comment id, state) of the "last sent" mark: a comment by the sending login on the page issue.
    (None, None, {}) when no page issue is set."""
    try:
        return marks.find(gh, cfg, root, MARK, {gh.login().lower()})  # read and written by the one login that sends
    except FactoryError:
        return None, None, {}


def load_state(root, gh, cfg):
    """What was last sent: the mark on the page issue (it lives on GitHub, never in a file on one computer)."""
    return mark_comment(gh, cfg, root)[2]


def save_state(root, state, gh, cfg):
    note = 'The last daily summary sent (kept by the factory).'
    marks.write(gh, cfg, root, MARK, state, note, {gh.login().lower()})


def listing(items, more):
    """Up to LIST_MAX lines, then one line that says how many were left out."""
    out = ['- ' + x for x in items[:LIST_MAX]]
    if len(items) > LIST_MAX:
        out.append('- and %d %s' % (len(items) - LIST_MAX, more))
    return out


REMIND_DAYS = 3  # an unchanged summary is sent again only after this many days, as a reminder


def build(data, state, cfg, today, names=()):
    """(text, state to keep once sent), or (None, reason) when there is nothing to send. Everything that waits for the
    owner counts (cards, plans, lessons, releases, choices), each with how long it has waited; the text says what
    changed since the last summary, and an unchanged one is not sent again for a few days."""
    if state.get('day') == today:
        return None, 'already sent today'
    rows = {flow.task_id(x['n']): x for x in data['cards']}
    landed = sorted(t for t in data['landed'] if not t.endswith(SPEC_SUFFIXES))  # a spec landing is not a task
    new = [t for t in landed if t not in set(state.get('landed', []))]
    cards = [x for x in data['cards'] if x['owner']]
    items = (
        [  # everything that waits: each card, and the releases and choices that are not cards
            {
                'key': 'card/%d@%s' % (x['n'], x.get('version', '')),
                'title': ('%s ' % x['plan_id'] if x.get('plan_id') else '') + x['title'],
                'since': x.get('since', ''),
            }
            for x in cards
        ]
        + [
            {
                'key': '%s@%s' % (i['item'], i['version']),
                'title': i.get('title') or i['item'],
                'since': i.get('since', ''),
            }
            for i in data.get('waiting') or []
            if i['item'].split('/')[0] in page.OTHER_KINDS
        ]
        + [{'key': 'note/' + n, 'title': n, 'since': ''} for n in data.get('owner_notes') or []]
    )
    waiting_keys = sorted(i['key'] for i in items)
    fresh = [i for i in items if i['key'] not in set(state.get('waiting', []))]
    gone = len(set(state.get('waiting', [])) - set(waiting_keys))
    asks = len(data.get('asks', []))
    waiting = len(items) + asks
    stuck = [x for x in data['cards'] if x['blocker'] and not x['owner']]
    stuck_key = sorted('%d:%s' % (x['n'], x['blocker']) for x in stuck)
    first = list(data.get('first') or [])
    changed = bool(new or fresh or gone or first != state.get('first', []) or stuck_key != state.get('stuck', []))
    if not changed:
        since = state.get('day') or ''
        quiet_days = (datetime.strptime(today, '%Y-%m-%d') - datetime.strptime(since, '%Y-%m-%d')).days if since else 99
        if not waiting and not first:
            return None, 'nothing to send: nothing new and nothing waits'
        if quiet_days < REMIND_DAYS:
            return None, 'nothing to send: nothing changed since the last summary on %s' % since
    mine = lambda x: '%s ' % clean(x['plan_id'], names, 30) if x.get('plan_id') else ''  # noqa: E731  the project's own id
    title = lambda t: (mine(rows[t]) if t in rows else '') + clean(rows[t]['title'] if t in rows else t, names, 60)  # noqa: E731
    address = str(cfg.get('page_address') or '')
    web = re.fullmatch(r'https?://\S+', address)  # the one address allowed in the text: the page's own
    where = 'Open the page: %s' % address if web else 'No page address is set yet: name it when set-up asks.'
    lines = ['Factory summary for %s.' % today]
    lines += ['Look first: %s' % clean(note, names, 140) for note in first[:3]]
    lines += ['Adoption found: %s' % clean(x, names, 100) for x in (data.get('matters') or [])[:3]]
    lines.append('Landed since the last summary: %d.' % len(new))
    lines += listing([title(t) for t in new], 'more')
    lines.append('Waiting for you: %d. %s' % (waiting, where))
    ages = sorted(items, key=lambda i: i.get('since') or '9')  # the longest wait first
    lines += listing(
        [
            '%s%s'
            % (
                clean(i.get('title') or i['item'], names, 60),
                ' (waiting %s)' % pagesays.waited(i['since']) if pagesays.waited(i.get('since')) else '',
            )
            for i in ages
        ],
        'more',
    )
    if state.get('day'):
        lines.append('Since the last summary: %d new waiting, %d decided or gone.' % (len(fresh), gone))
    lines.append('Stuck: %d.' % len(stuck))
    lines += listing(
        [
            '%s#%d %s: %s' % (mine(x), x['n'], clean(x['title'], names, 50), clean(x['blocker'], names, 80))
            for x in stuck
        ],
        'more',
    )
    return '\n'.join(lines[:MAX_LINES]) + '\n', {
        'day': today,
        'landed': landed,
        'stuck': stuck_key,
        'waiting': waiting_keys,
        'first': first,
    }


@kept
def run(root, cfg, gh, out=print):
    """Compute, decide and send. Returns True when a message was sent. With no page issue there is nowhere to keep what
    was last sent, so nothing is sent (said once per run): no local file decides what goes out."""
    from sfk.mergejob import rules_config

    # unreadable settings are refused here, not blamed on a missing page issue
    rules_config(root, 'refs/remotes/origin/' + cfg['main'], cfg)
    if mark_comment(gh, cfg, root)[0] is None:
        if 'no page issue' not in SAID:
            SAID.add('no page issue')
            out('summary: no page issue is set, so no summary is sent (what was last sent is kept on the page issue)')
        return False
    _, data = page.compute(root, cfg, gh, readings=NO_READINGS)
    text, kept = build(data, load_state(root, gh, cfg), cfg, fmt(now())[:10], leaks.terms(root))
    if text is None:
        out('summary: %s' % kept)
        return False
    cmd = cfg.get('summary_cmd')
    if not cmd:
        out(text.rstrip('\n'))
        out(
            'summary: no command to send it is named, so nothing was sent; '
            'name it when set-up asks for the command that sends the daily summary'
        )
        return False
    r = common.run(shlex.split(cmd) if isinstance(cmd, str) else list(cmd), stdin=text, timeout=60)
    if r.returncode != 0:
        raise FactoryError('summary_cmd failed (exit %d): %s' % (r.returncode, (r.stderr or r.stdout).strip()[:200]))
    save_state(root, kept, gh, cfg)
    out('summary sent (%d lines)' % len(text.splitlines()))
    return True
