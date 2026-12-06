"""Controls in plain words, each an owner's record. A control is an approvals record of the item
`control/<scope>` whose value is what the owner asked for; the newest honoured record of a scope is the one in force,
and `resume` ends a hold. The reader is `approvals.refusal` (who is an owner, the signature, the shape), the same as for
every other decision. A control only adds a hold, an order or a side to what the tick already does: it never reaches a
gate, a check, an approval or a card's own rule, and with every record gone the tick behaves as if none had been made.

Scopes: `team`, `card:<n>`, `role:<name>`, `side:<primary|secondary>` (value `pause`), `first:<n>` (`first`),
`other:<n>` (`other`: the card is run by the other family), `pace` (`auto` or `max-1` to `max-32`; a timed one carries
`until:<time>` as its version), `takeover`. Every one of these ends with `resume` on its scope."""

import json
from datetime import datetime, timedelta

from sfk import approvals, controlled
from sfk.common import ROLES, FactoryError, fmt, now, refuse_inside_agent
from sfk.words import say

PAUSE, FIRST, OTHER = controlled.PAUSE, controlled.FIRST, controlled.OTHER
TOP = 32  # the most agents `pace` can ask for (the values `max-1` to `max-32` are the ones a record may hold)
UNTIL = controlled.UNTIL


def _read(cfg, root):
    """[(when, scope, rec, name, why)] of every record of a `control/<scope>` in the store; `why` is '' for one the
    approvals reader honours (an owner, the shape, the signature) and the reason for one it does not."""
    store, _ = approvals.open_store(cfg, root)
    out = []
    for path in store.files() if store else []:
        try:
            rec = json.loads(path.read_text(encoding='utf-8'))
            item = rec['item']
            if not item.startswith('control/'):
                continue
            why = approvals.refusal(
                path, rec, store.cfg, {item: {'version': rec['version'], 'values': list(approvals.VALUES)}}
            )
            when = (rec['at'], int(rec['version']) if str(rec['version']).isdigit() else 0, path.name)
            out.append((when, item[len('control/') :], rec, path.name, why))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return out


def details(cfg, root):
    """[{scope, value, who, at}] of the controls in force (`controlled.in_force` decides which). The roster lists
    these."""
    held = controlled.in_force([(w, s, r, y) for w, s, r, _n, y in _read(cfg, root)], fmt(now()))
    return [{'scope': k, 'value': r['value'], 'who': r['who'], 'at': r['at']} for k, r in held.items()]


def in_force(cfg, root):
    """{scope: value} of the controls in force (see `details`)."""
    return {d['scope']: d['value'] for d in details(cfg, root)}


def refused(cfg, root):
    """[(file, reason)] for each control record that is not honoured (a stranger's, a bad shape, a bad signature), in
    the reader's own words: the roster says them, nothing is dropped silently."""
    return [(name, why) for _w, _s, _r, name, why in _read(cfg, root) if why]


def next_version(cfg, root, scope):
    """The version of the next record of a scope: one more than the records the store holds for it. A page press and
    a command both use it, so two presses at once have the same version and a person decides."""
    return str(1 + sum(1 for _w, s, *_ in _read(cfg, root) if s == scope))


def pressed_at(cfg, root, scope, value):
    """The time of the owner's newest press of `value` on `scope` while it stands ('' when there is none): a press that
    is applied once (a takeover, a halt) is applied by the tick that reads it first."""
    return next((d['at'] for d in details(cfg, root) if d['scope'] == scope and d['value'] == value), '')


def takeover_at(cfg, root):
    return pressed_at(cfg, root, 'takeover', 'takeover')


def halt_at(cfg, root):
    return pressed_at(cfg, root, 'halt', 'halt')


def pace(held):
    """The number of agents the owner asked for (a whole number from 1), or None for `auto` or no record."""
    value = held.get('pace', '')
    return int(value[4:]) if value.startswith('max-') and value[4:].isdigit() else None


WHERE = {'team': 'anywhere', 'card': 'on this card'}  # what a pause names, in the owner's words
APPROVED = 'Work you already approved can still land.'
STAYS = ' It stays until you end it, even if the card closes and is opened again.'


def said(scope):
    """The words a pause shows wherever it is shown or confirmed: what it holds, that approved work still lands, and how
    to stop everything."""
    kind, _, name = scope.partition(':')
    where = WHERE.get(kind) or 'on the %s %s' % (name, kind)
    return 'Paused: no agent starts %s. %s%s' % (
        where,
        APPROVED,
        ' To stop %s, halt: `factory halt`.' % ('landings too' if kind == 'team' else 'everything'),
    )


def page_lines(cfg, root, held=None):
    """A plain sentence for each order that stands (a pause, a card put first, a card handed over), for the top of the
    page: what it holds, since when, and the words that end it. A card order outlives the card closing, and is read
    again when the card is opened again."""
    out = []
    for d in held if held is not None else details(cfg, root):
        if d['value'] not in (PAUSE, FIRST, OTHER):
            continue
        kind, _, name = d['scope'].partition(':')
        at = datetime.strptime(d['at'][:10], '%Y-%m-%d')
        by = ' by your order of %d %s: `factory resume%%s`' % (at.day, at.strftime('%B'))
        if d['value'] == PAUSE:
            who = {'team': 'The whole team is', 'card': 'Card #%s is' % name}.get(kind, 'The %s %s is' % (name, kind))
            out.append(who + ' paused' + by % (' everything' if kind == 'team' else ' %s %s' % (kind, name)))
        else:
            what = 'goes first' if d['value'] == FIRST else 'goes to the other family'
            out.append('Card #%s %s' % (name, what) + by % ' %s %s' % (kind, name))
    return out


def page_items(gh, cfg, root):
    """The page's presses for what stands: one to end each pause, put-first and hand-over (`resume`), and, while
    another runner holds the project, one to take it over. Nothing is offered where the project keeps no records."""
    from sfk import decisions, halts

    if approvals.open_store(cfg, root)[0] is None:
        return []
    standing = [d for d in details(cfg, root) if d['value'] in (PAUSE, FIRST, OTHER)]
    out = [
        (d['scope'], 'resume', 'An order of yours stands', line)
        for d, line in zip(standing, page_lines(cfg, root, standing))
    ]
    if held := halts.other_runner(gh, cfg, root):
        out.append(('takeover', 'takeover', 'Another runner holds this project', held))
    items = []
    for scope, value, title, line in out:
        item = {
            'item': approvals.item('control', scope),
            'title': title,
            'version': next_version(cfg, root, scope),
            'values': [value],
        }
        items.append(dict(item, sentence=line.rstrip('.') + '. ' + decisions.plainly(cfg, item)))
    return items


def confirmed(scope, value):
    """What a press says it did, in the owner's words. An order about one card stays until the owner ends it, even if
    the card closes and is opened again, and it says so."""
    kind, _, name = scope.partition(':')
    text = {
        'pause': said(scope),
        'resume': 'Resumed: %s may start agents again.'
        % ('everything' if kind == 'team' else WHERE.get(kind, 'the %s %s' % (name, kind)).replace('on ', '')),
        'halt': 'Halted: nothing starts and nothing lands. `factory resume` lets the team start again, and '
        '`factory merge-job --clear` lets landings go on.',
        'first': 'Card %s takes the next free place.' % name,
        'other': 'Card %s goes to the other family.' % name,
    }.get(value) or (
        'The team runs at most %s agents.' % value[4:]
        if value.startswith('max-')
        else 'The team runs as many agents as its settings give.'
    )
    return text + STAYS * (kind in ('card', 'first', 'other') and value != 'resume')


def scope_of(value, words):
    """The scope a plain command names: `pause`, `pause card 3`, `pause role builder`, `pause side primary`, `first 3`,
    `other 3`. Refuses, in words, what it cannot read."""
    w = [x.lower() for x in words]
    if value == 'halt' and not w:
        return 'halt'
    if value == 'pace':
        if w == ['auto'] or (len(w) == 1 and w[0].isdigit() and 1 <= int(w[0]) <= TOP):
            return 'pace'
        raise FactoryError(
            say(
                'That is not a number of agents',
                'The team runs at most a whole number from 1 to %d, or auto' % TOP,
                'Say `factory pace 4` or `factory pace auto`',
            )
        )
    if value in (FIRST, OTHER):
        if len(w) == 1 and w[0].isdigit():
            return '%s:%s' % (value, w[0])
        raise FactoryError(
            say(
                'That needs a card number',
                'The card to put first or to hand over has to be named',
                'Say `factory %s 3`' % value,
            )
        )
    if value == 'resume' and len(w) == 2 and w[0] in (FIRST, OTHER) and w[1].isdigit():
        return '%s:%s' % (w[0], w[1])
    if value == 'resume' and w == ['halt']:  # the owner's halt: ended by a record of its own, for every loop
        return 'halt'
    if not w or w in (['all'], ['everything'], ['team']):
        return 'team'
    names = {
        'card': lambda x: x.isdigit(),
        'role': lambda x: x in ROLES,
        'side': lambda x: x in ('primary', 'secondary'),
    }
    if len(w) == 2 and w[0] in names and names[w[0]](w[1]):
        return '%s:%s' % (w[0], w[1])
    raise FactoryError(
        say(
            'That is not something to %s: %s' % ('hold' if value == PAUSE else 'resume', ' '.join(words)),
            'It names a card, a role, a side, or nothing for everything',
            'Say `card 3`, `role builder`, `side primary` or nothing',
        )
    )


NOTHING = 'No answer to the set-up questions alone lets it go'


def other_card(cfg, root):
    """What a refused hand-over adds: what would let the other family take the card (asked of the core on the settings
    as the hand-over would make them), or that no answer to the set-up questions alone would."""
    from chatstart.arrangement import ways  # at the call: it reads the core

    from sfk import agents
    from sfk.common import config_problems

    bad = config_problems(cfg)
    for role in ('spec_writer', 'builder'):
        swapped = agents.other_family_cfg(cfg, role)
        if [p for p in config_problems(swapped) if p not in bad]:
            out = ways(swapped, root, bad)
            short = [' '.join([w[0]] + [x for x in w if x.startswith('What you give up')]) for w in out]
            return 'What would work: ' + '; or '.join(short) if out else NOTHING
    return ''


def card_problem(gh, cfg, scope):
    """Words for why an order about a card is refused (the card is not there), else ''. A closed card is still a card:
    an order about one stands until it is ended. `gh` may be a function that makes the connection, asked only here."""
    kind, _, n = scope.partition(':')
    if kind not in ('card', FIRST, OTHER) or not n.isdigit():
        return ''
    try:
        issue = (gh() if callable(gh) else gh).issue(int(n))
    except KeyError:
        issue = None
    except FactoryError as e:
        if '404' not in str(e):  # GitHub could not be read, or not here: the order is harmless, so it is not refused
            return ''
        issue = None
    if issue and cfg['label'] in [x.get('name') for x in issue.get('labels') or []]:
        return ''
    return say(
        'There is no card #%s here' % n,
        'An order about a card that is not there would stand for nothing',
        'Look at `factory status` for the cards there are, and say a number from it',
    )


def press(cfg, root, value, words, who='', hours=0, gh=None):
    """The owner's press from a terminal: one record of `control/<scope>` in the store; returns what was written, in
    words. Refused inside an agent's run, where the settings sign the owner's records (the page presses there), and
    for a hand-over the settings forbid. `pace` takes a number or `auto` and, with `hours`, ends by itself."""
    refuse_inside_agent(value)
    store, _ = approvals.open_store(cfg, root)
    scope = scope_of(value, words)
    if gh and value != 'resume' and (why := card_problem(gh, cfg, scope)):  # `resume` ends an order of a card gone
        raise FactoryError(why)
    if why := controlled.refused(cfg, store, value):
        got = other_card(cfg, root) if why != 'signed' else ''
        raise FactoryError(
            say(
                "This project signs the owner's records, or keeps none on this computer",
                'A command here cannot write one',
                'The page can end an order of yours, but it cannot start one yet',
            )
            if why == 'signed'
            else say('Nothing was written', why, f'{got}; or keep it' if got else 'Keep the card on its own family')
        )
    owners = [str(o) for o in cfg.get('owners') or []]
    who = (who or (owners[0] if len(owners) == 1 else '')).strip().lower()
    if why := approvals.who_problem(who, cfg):
        raise FactoryError(why)
    item = approvals.item('control', scope)
    version = next_version(cfg, root, scope)
    if value == 'pace':  # the number (or auto) is the record's value, and its end time is its version
        value = 'auto' if words == ['auto'] else 'max-%s' % words[0]
        version = UNTIL + fmt(now() + timedelta(hours=hours)) if hours else version
    via = 'practice' if approvals.strength(cfg) == 'practice' else 'local'
    rec = {'item': item, 'version': version, 'value': value, 'who': who, 'at': fmt(now()), 'via': via}
    try:  # a stop is marked too where there is a key, so that a later forged one cannot stand beside it
        rec = approvals.seal(store, rec)
    except FactoryError:
        if not approvals.stops(rec):  # with no key yet only a stop is written, unmarked
            raise
    store.put(rec)
    return confirmed(scope, value)


def hold_now(gh, cfg, root):
    """The owner's halt in force here from the moment it is typed, and on GitHub (the loops read it from there): without
    this the record would wait for the next pass to be found. Words for what happened."""
    from sfk import halts

    try:
        halts.owner_halt(gh() if callable(gh) else gh, cfg, root, halt_at(cfg, root))
    except FactoryError as e:
        return 'It takes hold at the next pass: GitHub could not be told yet (%s).' % e
    return 'It is in force now, here and on GitHub.'


def resume_words(gh, cfg, root, rec=None, who='', out=print):
    """`factory resume` with no words: lifts the team's halt and the landing halt the owner's own halt raised, ends the
    owner's halt for every loop and account (a `resume` record on `halt`: no loop raises it again), and says what it
    ended and what is still paused, with the exact words to end that."""
    from sfk import halts, runner
    from sfk.common import merge_halted

    owner = halt_at(cfg, root)
    ended = runner.resume(root, rec, out=out, gh=gh, cfg=cfg)
    if owner:
        if (merge_halted(root) or '').startswith(halts.WHY):
            halts.lift(gh, cfg, root, 'lander')
        try:
            press(cfg, root, 'resume', ['halt'], who)
            out("The owner's halt is ended for every runner and checks machine.")
        except FactoryError as e:
            out("The owner's halt record could not be ended (%s): %s" % (e, 'it may be raised again at the next pass'))
    paused = [d for d in details(cfg, root) if d['value'] == PAUSE]
    held = [d for d in details(cfg, root) if d['value'] in (PAUSE, FIRST, OTHER)]
    if len(held) == 1 and held[0]['scope'] == 'team':  # a bare pause is the only thing held: a bare resume ends it
        press(cfg, root, 'resume', [], who)
        out("The whole team's pause is ended: agents start again.")
        paused = []
    for line in page_lines(cfg, root, paused):
        out('Still paused: ' + line[0].lower() + line[1:])
    return ended
