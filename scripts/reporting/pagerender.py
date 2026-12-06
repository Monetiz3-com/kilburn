"""The page as drawn: the page body (markdown) and the page file (HTML) that are made from what `sfk/page.py` has
computed. The computing side stays in the core, because the queue and the owner's records are checked against it; this
side draws it and decides nothing: no verdict, landing, label or card state is read back from it."""

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from chatstart import filesafe

from reporting import pagesays
from sfk import approvals, leaks, pack, page, words
from sfk.common import CHOICE_LABELS, FactoryError, fmt
from sfk.leaks import safe

POST_LIMIT = 60000  # GitHub holds 65,536 characters in an issue body: what the page must fit, with room to spare

BOX = re.compile(r'`([^`\n]+)`')
KIT_LINE = re.compile(  # exactly what `pagewords.approve_command` builds, and nothing that only looks like it
    r'python3 \$KIT/scripts/factory\.py approve-local --item [\w/.:@-]+ --version [\w:.-]+ --value [\w-]+'
)


def plain_text(text):
    """Outside text (a card's title, a file name) as it enters a sentence: no backtick of its own, so it can never
    open or close a command."""
    return str(text).replace('`', "'")


def with_box(lead, text, limit, names):
    """A sentence, then each command it names alone in a box of plain text (one entry: its lines stay together). An
    escaped backtick would be pasted into a shell whole, and a shell runs what stands between two of them."""
    said = safe(
        BOX.sub(lambda m: 'the command below' if KIT_LINE.fullmatch(m.group(1)) else m.group(1), str(text)),
        limit,
        names,
    )
    boxes = [c for c in BOX.findall(str(text)) if KIT_LINE.fullmatch(c) and safe(c, 400, names, markup=False) == c]
    return lead + said + ''.join('\n\n```\n%s\n```' % c for c in boxes)


CUT = '\n\n(cut at %d characters: `factory status` lists every card that waits for you)\n'
MAX_ROWS = 8
TEMPLATE = Path(__file__).resolve().parent.parent.parent / 'templates' / 'page.html'
STANDING = {  # what the owner answered without a row on the page, and what ends the answer
    'settings/deploy-answer': 'that nothing goes live here; a changed workflow or script ends it',
    'settings/fresh-yes-': 'yes to plan {} of a fresh start, for it only; a change of commit, folder or name ends it',
}


def standing_lines(items):
    """One sentence for each standing answer: what was said (a plan's yes names the plan), who said it, when, and what
    voids it."""
    keys = [next((k for k in STANDING if i['item'].startswith(k)), None) for i in items]
    return [
        'You said %s (%s, %s)' % (STANDING[k].format(i['item'][len(k) :]) if k else i['item'], i['who'], i['at'][:10])
        for i, k in zip(items, keys)
    ]


BUTTONS = dict(
    {'approve': 'Approve', 'hold': 'Hold', 'promote': 'Promote', 'reopen': 'Open the card again'}, **CHOICE_LABELS
)


def _when(t):
    return fmt(datetime.fromtimestamp(t, timezone.utc)) if t else 'never'


def own(x, names, say=safe):
    """The project's own id of a card, then a space, for the front of its line ('' when it has none); `say` cleans it
    for the page the line is on (the HTML page cleans and escapes in its own way)."""
    return '%s ' % say(x['plan_id'], 30, names) if x.get('plan_id') else ''


def card_line(x, names):
    text = ['- %s#%d %s [%s]' % (own(x, names), x['n'], safe(x['title'], 50, names), x['stage'])]
    for key in ('kind', 'holder', 'attempts', 'wait', 'recut', 'checks', 'verdict', 'unstable', 'beside'):
        if x.get(key):
            text.append(x[key])
    if x.get('unproven'):
        text.append('Unproven: ' + safe(x['unproven'], 120, names))
    if x['blocker'] and not x['owner']:
        text.append(safe(x['blocker'], 240, names))
    return ' · '.join(text)


def waited_text(x):
    age = pagesays.waited(x.get('since'))
    return ' (waiting %s)' % age if age else ''


def render(*args, **kw):
    """The page body, at most POST_LIMIT characters: when it is too long the card list goes first (in `_render`), then
    rows of the roadblocks and of the look-first list, whichever shows more rows (each keeps its heading and a row).
    The owner's list never gives up a row, because each is something the owner acts on, so long as the rows themselves
    fit (about 700 rows of ordinary length make 60,000 characters); a cut in the middle is the last resort, made so
    that the notice fits inside the limit too, and says where to read the rest."""
    caps, sizes = {'first': MAX_ROWS, 'owner': 10**6, 'roadblocks': MAX_ROWS}, {}
    body = _render(*args, caps=dict(caps), sizes=sizes, **kw)
    while len(body) > POST_LIMIT:
        shown = {k: min(caps[k], sizes[k]) for k in caps}
        pick = [k for k in ('roadblocks', 'first') if shown[k] > 1]
        if not pick:
            break
        caps[max(pick, key=shown.get)] = shown[max(pick, key=shown.get)] - 1
        body = _render(*args, caps=dict(caps), sizes=sizes, **kw)
    if len(body) > POST_LIMIT:
        notice = CUT % POST_LIMIT
        body = body[: POST_LIMIT - len(notice)].rsplit('\n', 1)[0] + notice
    return body


def _render(
    main,
    rows,
    done,
    total,
    how,
    roadblocks,
    fresh,
    product,
    asks,
    names=(),
    holds=(),
    approval='',
    first=(),
    unwritten='',
    matters=(),
    others=(),
    code='',
    checks='',
    agents='',
    standing=(),
    caps=None,
    sizes=None,
):
    caps = caps or {'first': MAX_ROWS, 'owner': 10**6, 'roadblocks': MAX_ROWS}
    sizes = {} if sizes is None else sizes  # how long each list is, for `render`
    sizes.update(first=len(first), roadblocks=len(roadblocks))
    owner = []
    plain = [x for x in rows if x.get('cleared') and not x['risky']]
    if plain:  # cleared plain cards can be approved together
        owner.append(
            '- plain, cleared and waiting for your approval together: '
            + ', '.join('#%d%s' % (x['n'], waited_text(x)) for x in plain)
        )
    owner += [
        '- #%d %s: risky, cleared and waiting for your approval%s'
        % (x['n'], safe(x['title'], 50, names), waited_text(x))
        for x in rows
        if x.get('cleared') and x['risky']
    ]
    owner += [
        '- #%d %s: %s%s' % (x['n'], safe(x['title'], 50, names), safe(x['blocker'], 120, names), waited_text(x))
        for x in rows
        if x['owner'] and not x.get('cleared')
    ]
    owner += ['- #%d %s' % (a['number'], safe(a.get('title'), 90, names)) for a in asks]
    screens = [x for x in rows if x.get('screen')]  # a plan whose change waits for the owner is written, not blank
    owner += ['- ' + safe(unwritten, 300, names)] if unwritten and not screens else []
    owner += [
        with_box('- %s: ' % safe(i['title'], 70, names), i.get('sentence'), 2 * SENTENCE_LIMIT, names) for i in others
    ]
    owner += ['- task %s is held too long: %s' % (h['key'], safe(h['text'], 200, names)) for h in holds]
    pct = '%d%%' % round(100.0 * done / total) if total else 'n/a'
    lines = ['Written from the latest version of main (%s).' % main[:12], page.MARK, '# Kilburn status page', '']
    if approval == approvals.MARKS['practice']:  # a standing line, on the first screen, in plain words
        lines += ['> ' + approvals.PRACTICE_LINE, '', '> ' + approvals.HONEST_LIMIT, '']
    if first:  # what the owner reads before anything else, in the one order (`first_items`)
        lines += ['## Look at this first'] + ['- ' + safe(x, SENTENCE_LIMIT, names) for x in first[: caps['first']]]
        lines += ['- and %d more' % (len(first) - caps['first'])] if len(first) > caps['first'] else []
        lines += ['']
    lines += ['## Waiting for the owner']
    sizes['owner'] = len(owner)
    lines += owner[: caps['owner']] or ['- nothing']
    if len(owner) > caps['owner']:
        lines.append('- and %d more' % (len(owner) - caps['owner']))
    for x in rows:
        if x.get('owner') and 'approve-local' in x.get('press', '') and not x.get('plan_items'):  # a plan has its own
            lines += [with_box('  - #%d: ' % x['n'], x['press'], 400, names)]
    for x in screens:  # a plan waiting for approval: one screen, from the plan's own files
        shown = ((x.get('plan_items') or [{}])[0].get('version') or x.get('version') or '')[:12]
        lines += ['', '## Plan #%d, waiting for your approval (version %s)' % (x['n'], shown)]
        for i in x.get('plan_items') or []:  # and how to press it: the command in a box of its own
            lines += [with_box('- ', i['sentence'], 700, names)]
        for heading, said in x['screen']:
            lines += ['**%s**' % heading] + [
                '- ' + safe(t, 1000 if heading == pack.COMMANDS else 120, names) for t in said
            ]
    by = {}
    for x in rows:
        by[x['stage']] = by.get(x['stage'], 0) + 1
    lines += ['', '**Done:** %s (%s/%s %s)' % (pct, done if done is not None else '?', total or '?', how)]
    lines += ['**Cards by state:** ' + (', '.join('%s %d' % kv for kv in sorted(by.items())) or 'none')]
    lines += ['**Checks:** %s' % checks] * bool(checks)
    lines += ['**Agents:** ' + safe(agents, 300, names)] * bool(agents)
    if approval:
        lines += ['**Approvals:** %s' % approval]
    lines += ['']
    lines += ['## Roadblocks'] + (
        ['- ' + safe(r, SENTENCE_LIMIT, names) for r in roadblocks[: caps['roadblocks']]] or ['- none']
    )
    lines += ['- and %d more' % (len(roadblocks) - caps['roadblocks'])] if len(roadblocks) > caps['roadblocks'] else []
    if matters:  # the as-is file is data; the owner reads the ten that matter, chosen by one stated rule
        lines += ['', '## What adoption found: the ten that matter']
        lines += [
            'Chosen by one rule: checks that prove little first, then the areas with the most documents out of step.'
        ]
        lines += ['- ' + safe(m, 160, names) for m in matters[:10]]
        lines += ['- and %d more in the project, left out here' % (len(matters) - 10)] * (len(matters) > 10)
    if standing:  # nothing here can be pressed: these are said, and are given only by the owner's commands
        lines += ['', '## What you have answered'] + ['- ' + safe(x, 300, names) for x in standing_lines(standing)]
    if code:  # the reader's own sentences about the code of main
        lines += ['', '## The code, in numbers', safe(code, 700, names)]
    tail = ['', '## Spec freshness', 'Last product change on main: %s.' % _when(product)]
    for f in fresh:
        tail.append(
            '- %s %s (last change %s)' % ('STALE' if f['stale'] else 'ok', safe(f['path'], 90, names), _when(f['at']))
        )
    if not fresh:
        tail.append('- no product documents are named yet (spec_files)')
    # the owner's items, the first items and the roadblocks come first and are never cut; the card list is what gives
    # way, and says how much it left out
    room = POST_LIMIT - len('\n'.join(lines + tail)) - 200
    cards_ = [card_line(x, names) for x in rows if x['stage'] != 'done']
    kept, used = [], 0
    for line in cards_:
        if used + len(line) + 1 > room:
            break
        kept.append(line)
        used += len(line) + 1
    left = len(cards_) - len(kept)
    ended = sum(x['stage'] == 'done' for x in rows)
    kept = kept or ['- no card is open now' + ('; %d landed (they are in the count above)' % ended if ended else '')]
    section = ['', '## Cards'] + kept + (['- and %d more cards, left out to fit this page' % left] if left else [])
    return '\n'.join(lines + section + tail) + '\n'  # too long: `render` shortens the lists, then cuts


def _text(value, limit, names):
    return html.escape(safe(value, limit, names, markup=False), quote=True)


def _buttons(item, url):
    out = []
    for value in item['values']:
        out.append(
            '<form method="post" action="%s"><input type="hidden" name="item" value="%s">'
            '<input type="hidden" name="version" value="%s"><input type="hidden" name="value" value="%s">'
            '<button type="submit">%s</button></form>'
            % (
                html.escape(url, quote=True),
                html.escape(item['item'], quote=True),
                html.escape(item['version'], quote=True),
                html.escape(value, quote=True),
                html.escape(
                    'Start again'
                    if item['item'].startswith('halt/')
                    else (item.get('labels') or {}).get(value) or BUTTONS.get(value, value)
                ),
            )
        )
    return ''.join(out)


def render_html(data, cfg, names=()):
    """The page as one HTML file that needs nothing from the network. Text from a card is cleaned as the issue page
    cleans it and then escaped, so it is shown as text and never as markup. The same facts give the same bytes."""
    rows = sorted(data['cards'], key=lambda r: r['n'])
    url = page.approve_url(cfg)
    parts = [
        '<p class="note"><strong>%s</strong></p>' % _text(x, SENTENCE_LIMIT, names) for x in data.get('notes') or []
    ]
    parts += [
        '<p class="note">Adoption found: %s</p>' % _text(x, SENTENCE_LIMIT, names) for x in data.get('matters') or []
    ]
    parts += ['<p class="note">%s</p>' % _text(data.get('code', ''), 700, names)] * bool(data.get('code'))
    parts += ['<p class="note">Agents: %s</p>' % _text(data.get('agents', ''), 300, names)] * bool(data.get('agents'))
    parts += ['<p class="note">%s</p>' % _text(data.get('reviewer', ''), 300, names)] * bool(data.get('reviewer'))
    parts.append('<h2>Waiting for you</h2>')
    items = sorted(data.get('waiting', []), key=lambda i: i['item'])
    parts += ['<p class="note">%s</p>' % _text(x, SENTENCE_LIMIT, names) for x in data.get('owner_notes') or []]
    if not items and not data.get('owner_notes'):
        parts.append('<p>Nothing waits for you.</p>')
    elif not url:
        parts.append('<p class="note">Nothing here can be pressed. Each item says how to decide it.</p>')
    parts.append('<ul>')
    for item in items:
        screen = ''.join(
            '<p><strong>%s</strong></p><ul>%s</ul>'
            % (
                html.escape(h),
                ''.join('<li>%s</li>' % _text(t, 1000 if h == pack.COMMANDS else 120, names) for t in said),
            )
            for h, said in item.get('screen') or []
        )
        parts.append(
            '<li><strong>%s</strong>%s<br>%s<br>%s%s</li>'
            % (
                _text(item['title'], 60, names),
                html.escape(' (waiting %s)' % pagesays.waited(item['since']))
                if pagesays.waited(item.get('since'))
                else '',
                _text(item.get('sentence'), SENTENCE_LIMIT, names),
                _buttons(item, url) if url else '',
                screen,
            )
        )
    parts.append('</ul>')
    versioned = {i['item'] for i in items}

    def section(title, picked, why):
        parts.append('<h2>%s</h2><ul>' % title)
        if picked:
            parts.extend(
                '<li>%s#%d %s%s</li>' % (own(x, names, _text), x['n'], _text(x['title'], 60, names), why(x))
                for x in picked
            )
        else:
            parts.append('<li>none</li>')
        parts.append('</ul>')

    def progress(x):
        more = ', '.join(_text(x.get(k), 80, names) for k in ('attempts', 'wait') if x.get(k))
        return ' (%s%s)' % (_text(x.get('holder') or x['stage'], 40, names), '; ' + more if more else '')

    rest = [
        x
        for x in rows
        if x['stage'] not in page.FINISHED_STAGES
        and (x.get('item') or approvals.item('card', x['n'])) not in versioned
        and not {pi['item'] for pi in x.get('plan_items') or []} & versioned
    ]
    blocked = [x for x in rest if x.get('wait') or x.get('blocker') or x.get('owner') or x.get('refused')]
    section('In progress', [x for x in rest if x not in blocked], progress)
    section(
        'Waiting',
        blocked,
        lambda x: (
            ': %s'
            % _text(x.get('wait') or x.get('blocker') or x.get('refused') or 'a person has to look at it', 120, names)
        ),
    )
    titles = {str(x['n']): x['title'] for x in rows}
    parts.append('<h2>Landed</h2><ul>')
    for tid in sorted(data.get('landed', []), key=lambda t: (len(t), t)):
        parts.append(
            '<li>%s</li>' % (('#%s %s' % (tid, _text(titles[tid], 60, names))) if tid in titles else html.escape(tid))
        )
    if not data.get('landed'):
        parts.append('<li>nothing yet</li>')
    parts.append('</ul><h2>Waves</h2><ul>')
    for w in data.get('waves') or []:
        done = ', '.join('%d %s' % (n, k) for k, n in sorted(w['tasks'].items()))
        held = list(w.get('waiting', {}).items())
        more = ''.join(
            '; %s waits: %s' % (html.escape(k), _text(v, 100, names)) for k, v in held[:3]
        ) + '; and %d more' % (len(held) - 3) * (len(held) > 3)
        parts.append(
            '<li>%s: tasks %s (%s)%s; the goal and the minutes: <code>factory report --wave %s</code></li>'
            % (
                html.escape(w['wave']),
                'closed' if w['closed'] else 'open',
                html.escape(done),
                more,
                html.escape(w['wave'].replace('wave-', '', 1) if w['wave'][5:].isdigit() else w['wave']),
            )
        )
    parts.append('<li>none yet</li>' if not data.get('waves') else '')
    parts.append('</ul><h2>Last release</h2>')
    rel = data.get('release')
    parts.append(
        '<p>%s on <code>%s</code></p>' % (html.escape(str(rel.get('state'))), html.escape(str(rel.get('main'))[:12]))
        if rel
        else '<p>No release yet.</p>'
    )
    if data.get('standing'):  # said, never pressed
        parts.append('<h2>What you have answered</h2><ul>')
        parts += ['<li>%s</li>' % _text(x, 300, names) for x in standing_lines(data['standing'])] + ['</ul>']
    if data.get('approvals'):
        parts.append('<p class="note">Your approvals here are %s.</p>' % html.escape(data['approvals']))
    parts.append(
        '<p class="note">Runner last ran: %s. Machine last tested main: %s.</p>'
        % (
            html.escape(words.ago(data['last_runner']) if data.get('last_runner') else 'not known'),
            html.escape(words.ago(data['last_machine']) if data.get('last_machine') else 'not known'),
        )
    )
    try:
        template = TEMPLATE.read_text(encoding='utf-8')
    except OSError as e:
        raise FactoryError('the page template %s cannot be read (%s)' % (TEMPLATE, e.strerror or e)) from None
    return template.replace('{{main}}', html.escape(data['main'][:12])).replace('{{body}}', '\n'.join(parts))


SENTENCE_LIMIT = 2000  # an item is cut only past this (an owner's item past twice this: 4,000); a page holds 60,000


TEXT_FIELDS = (
    'kind',
    'title',
    'blocker',
    'wait',
    'refused',
    'sentence',
    'attempts',
    'holder',
    'recut',
    'checks',
    'verdict',
    'unproven',
    'unstable',
)


def published(data, names=()):
    """The copy of page.json that leaves the machine: text a card carried is cleaned as the page cleans it."""
    clean = lambda row: {  # noqa: E731
        k: safe(v, 2 * SENTENCE_LIMIT if k == 'sentence' else 160, names, markup=False)
        if k in TEXT_FIELDS
        else [[h, [safe(t, 120, names, markup=False) for t in said]] for h, said in v]
        if k == 'screen'
        else v
        for k, v in row.items()
    }
    return dict(data, cards=[clean(x) for x in data['cards']], waiting=[clean(x) for x in data.get('waiting', [])])


def write_files(root, cfg, gh, out_dir, readings=None, data=None):
    """`factory page --out DIR` (and the machine pass, with `page_dir` set): page.json and index.html from the same
    facts, each written only when its bytes changed. Returns the names written."""
    if data is None:
        _, data = page.compute(root, cfg, gh, readings)
    names = leaks.terms(root)
    texts = {
        'page.json': json.dumps(published(data, names), indent=1, sort_keys=True) + '\n',
        'index.html': render_html(data, cfg, names),
    }
    out_dir, written = Path(out_dir), []
    for name, text in texts.items():
        path = out_dir / name
        if not (path.exists() and path.read_text(encoding='utf-8') == text):
            filesafe.put(root, path, text)
            written.append(name)
    return written
