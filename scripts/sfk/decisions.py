"""The owner's choices on a parked card, from the records the page's button writes (T19).

Each machine pass copies in new records and reads them with the one reader (`approvals.read`). A valid choice
(`drop`, `simpler`, `more`, `retry`) is written to the card as one comment by the machine's account: the sentence and a
marker naming the choice and the park it was given for. The runner's own step reads that comment, and only from the
machine's account, and releases the card (`runner.release`, the one place that does it). The two accounts differ, and
only the runner's account can edit the card's state, so the choice travels on GitHub: nothing here lives in a local file
except the machine's ledger of what it has acted on. A record for a park the card has left is refused, with the reason,
and the page lists it.
"""

import hashlib
import json
import os
import re

from management import pagewords

from . import approvals, halts
from .common import CHOICES as COMMON_CHOICES
from .common import FactoryError, git, halt_file, made_by, makers, merge_halt_file, merge_halted

CHOICES = tuple(c for c in COMMON_CHOICES if c != 'accept')  # a plan's `accept` is read on the plan's own item
ADVICE = (
    'advisory',
    'inherited',
    'readback',
)  # the parks whose `accept` is the card's own: a review that named no blocker
STATE_ID = (
    'parked',
    'parked_from',
    'parked_why',
    'blocked_why',
    'fails',
    'spec_fails',
    'more',
    'spec_more',
    'more_used',
    'simpler_cut',
)
MARK = re.compile(r'<!-- factory-choice (\w+) ([0-9a-f]{12}) -->')
REFUSED = re.compile(r'<!-- factory-refused (\w+) ([0-9a-f]{12}) -->')


def refused_marker(choice, mark):
    """The marker a refusal carries, which `REFUSED` reads back: that choice is not tried again on that park."""
    return '<!-- factory-refused %s %s -->' % (choice, mark)


NOT_PRESSES = ('control/', 'settings/deploy-answer', 'settings/fresh-yes-')  # orders and typed answers: no press
HIDDEN = ('already applied',)  # history, not a refusal the owner needs to read


def park_mark(n, st):
    """What one park of card #n is, from its own state: a change in that state (more attempts, a re-cut, a new park)
    voids a pending press."""
    mark = json.dumps({k: st.get(k) for k in STATE_ID}, sort_keys=True)
    return hashlib.sha256(('%s|%s' % (n, mark)).encode()).hexdigest()[:12]


def version_of(n, st):
    return 'state:' + park_mark(n, st)


def chosen(gh, cfg, n, st, me):
    """The choice the machine wrote for the card's present park, or '' (read only from the machine's account; one
    the runner already refused for this park is not tried again)."""
    machine = (cfg['accounts'].get('merger') or '').lower()
    if not machine or not st.get('parked'):
        return ''
    here, found, refused_ = park_mark(n, st), '', set()
    for c in gh.comments(n):
        who = ((c.get('user') or {}).get('login') or '').lower()
        body = c.get('body') or ''
        if who == machine:
            for choice, mark in MARK.findall(body):
                if mark == here and (choice in CHOICES or (choice == 'accept' and st.get('parked_why') in ADVICE)):
                    found = choice
        elif who == str(me).lower():
            refused_ |= {x for x, mark in REFUSED.findall(body) if mark == here}
    return '' if found in refused_ else found


def _halt_reason(path):
    try:
        return path.read_text(errors='replace', encoding='utf-8').strip()
    except OSError:
        return ''


def plainly(cfg, item):
    """How the owner answers this item: the buttons where the page has them, else the one command to copy (never a
    button the page does not have)."""

    return pagewords.press_sentence(cfg, item)


def halt_items(root, cfg=None, gh=None):
    """The page's items for the two halts (team: a safety block; lander: main was not what it checked): one choice,
    to start again, for the halt's own version, so a press for an earlier halt lifts nothing."""
    out = []
    for name, path in (('team', halt_file(root)), ('lander', merge_halt_file(root))):
        why = merge_halted(root) if name == 'lander' else (_halt_reason(path) if path.exists() else '')
        if why or os.path.lexists(path):  # the lander's one reader: empty, a folder or a broken link is a halt too
            ident = halts.ident(name, path)  # a repeat halt is a new halt
            try:  # the halt's own id on GitHub, when it has one: a file put back from the mark must not look new
                got = halts.marks(gh, cfg, root) if gh else None
                ident = (got and got[1].get(name) or (ident,))[0]
            except FactoryError:
                pass
            version = 'halt:' + ident
            title, sentence = pagewords.HALTED[name]
            item = {'item': approvals.item('halt', name), 'title': title, 'version': version, 'values': ['retry']}
            out.append(dict(item, sentence=sentence + ' ' + plainly(cfg or {}, item)))
    return out


def main_items(gh, cfg, root):
    """A main that stayed red (it failed its own tests twice) always offers the owner one press: test it again. The
    version is the red result itself, so a press for an earlier red does nothing."""
    from . import approvals
    from .mergejob import MAIN

    main = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main'], check=False).stdout.strip()
    if not main:
        return []
    for st in made_by(gh, main, MAIN, makers(cfg)):  # the newest only
        if st.get('state') == 'failure' and 'attempt 2' in (st.get('description') or ''):
            title, said = pagewords.MAIN_RED
            item = {
                'item': approvals.item('main', 'again'),
                'title': title,
                'version': 'red:' + main[:12],
                'values': ['retest'],
            }
            return [dict(item, sentence=said + ' ' + plainly(cfg, item))]
        break
    return []


def offered(gh, cfg, root):
    """Every item waiting for the owner, as the reader wants it: {item: {version, values}}, and card number by item."""
    from adoption import adopt
    from inbox import confirm as inbox_confirm
    from infra import page as infra_page
    from management import controls
    from reporting import settingswords

    from . import page, queue, release

    landed = adopt.landed(gh, cfg, root, 'refs/remotes/origin/' + cfg['main'])
    rows = page.cards(root, cfg, gh, landed)
    items = {i['item']: {'version': i['version'], 'values': i['values']} for i in page.waiting_items(rows)}
    items.update(
        {i['item']: {'version': i['version'], 'values': i['values']} for i in release.release_items(gh, cfg, root)}
    )
    items.update({i['item']: {'version': i['version'], 'values': i['values']} for i in halt_items(root, cfg, gh)})
    items.update(
        {i['item']: {'version': i['version'], 'values': i['values']} for i in queue.hold_items(root, cfg, gh, landed)}
    )
    items.update(
        {i['item']: {'version': i['version'], 'values': i['values']} for i in adopt.finding_items(gh, cfg, root)}
    )
    items.update(
        {i['item']: {'version': i['version'], 'values': i['values']} for i in adopt.merged_items(gh, cfg, root)}
    )
    items.update({i['item']: {'version': i['version'], 'values': i['values']} for i in main_items(gh, cfg, root)})
    items.update(
        {i['item']: {'version': i['version'], 'values': i['values']} for i in inbox_confirm.items(gh, cfg, root)}
    )
    items.update(infra_page.offered(gh, cfg, root))
    items.update(
        {i['item']: {'version': i['version'], 'values': i['values']} for i in controls.page_items(gh, cfg, root)}
    )
    items.update(
        {i['item']: {'version': i['version'], 'values': i['values']} for i in settingswords.items(gh, cfg, root)}
    )
    return items, {approvals.item('card', x['n']): x['n'] for x in rows}


def apply(gh, cfg, root, out=print):
    """One machine pass: copy new records in and write each valid choice to its card once. Returns what it did."""
    store, ledger = approvals.open_store(cfg, root)
    if store is None:
        return []
    approvals.sync(cfg, store)
    items, numbers = offered(gh, cfg, root)
    ok, _refused = approvals.read(store, ledger, cfg, items)
    done = []
    for rec in ok:
        if rec['item'].startswith('halt/'):  # the owner lets a halted team or lander start again, once
            name = rec['item'].split('/', 1)[1]
            halts.lift(gh, cfg, root, name)  # lift the halt: its file, then its mark
            done.append('the owner started the %s again' % {'team': 'team', 'lander': 'merge job'}[name])
            out(done[-1])
            ledger.mark(rec)
            continue
        if rec['item'].startswith('main/'):  # test main again: its red result is cleared, and the next pass tests it
            from .mergejob import MAIN

            main = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main']).stdout.strip()
            gh.post_status(main, MAIN, 'pending', 'main %s: the owner asked for it to be tested again' % main[:12])
            done.append('the owner asked for main to be tested again')
            out(done[-1])
            ledger.mark(rec)
            continue
        if rec['item'].startswith('finding/'):
            from adoption import adopt

            # the owner dealt with what the scan found: it is not told again
            adopt.mark_handled(gh, cfg, root, rec['item'].split('/', 1)[1])
            done.append('the owner recorded a finding as handled')
            out(done[-1])
            ledger.mark(rec)
            continue
        if rec['item'].startswith('merged/'):  # the owner looked at a change merged without the factory's approval
            from adoption import adopt

            adopt.mark_merged_handled(gh, cfg, rec['item'].split('/', 1)[1], root)
            done.append('the owner recorded a merge as handled')
            out(done[-1])
            ledger.mark(rec)
            continue
        if rec['item'].startswith('inbox/'):  # the owner pressed on something they said: act on it, or drop it
            from inbox import confirm as inbox_confirm

            done.append(inbox_confirm.apply(gh, cfg, root, rec, out))
            ledger.mark(rec)
            continue
        if rec['item'].startswith('infra/'):  # the owner approved one exact plan: it is kept on the pull request
            from infra import page as infra_page

            done.append(infra_page.apply(gh, cfg, rec, out, root))
            ledger.mark(rec)
            continue
        if rec['item'].startswith('goal/'):  # a goal that used up its replans: one more try, or dropped for good
            card = int(rec['item'].split('/', 1)[1])
            gh.comment(card, 'Factory count: goal_%s +1' % ('more' if rec['value'] == 'more' else 'drop'))
            done.append('the owner chose to %s the goal of card #%d' % (rec['value'], card))
            out(done[-1])
            ledger.mark(rec)
            continue
        if rec['item'].startswith('hold/'):  # a task held by a card closed by hand: open it again, or drop it for good
            card = int(rec['item'].split('/', 1)[1])
            if rec['value'] == 'reopen':
                gh.reopen_issue(card)
            else:
                gh.add_labels(card, ['dropped'])
            done.append('the owner chose to %s card #%d' % (rec['value'], card))
            out(done[-1])
            ledger.mark(rec)
            continue
        n = numbers.get(rec['item'])
        if rec['value'] not in (*CHOICES, 'accept') or n is None:  # (the runner refuses an accept that is not its)
            continue
        if write_choice(gh, n, rec['value'], rec['version'][len('state:') :]):  # (once: a crash leaves the comment)
            done.append('#%d: the owner chose %s' % (n, rec['value']))
            out(done[-1])
        ledger.mark(rec)
    return done


def write_choice(gh, n, value, mark):
    """Write a choice to card `n` once: one comment of the machine's own account, which the runner's step reads. True
    when it wrote it, False when this account already had."""
    marker, me = '<!-- factory-choice %s %s -->' % (value, mark), gh.login()
    if any(marker in (c.get('body') or '') and (c.get('user') or {}).get('login') == me for c in gh.comments(n)):
        return False
    gh.comment(n, 'Factory: the owner chose %s. The runner applies it next.\n\n%s' % (value, marker))
    return True


def press_of(cfg, root, name, held=False):
    """(item, value) of the record file `name` in the store, or ('', '') when it cannot be read; with `held`, the (item,
    version) of it when it is a hold, else ()."""
    store, _ = approvals.open_store(cfg, root)
    try:
        rec = json.loads((store.dir / name).read_text(encoding='utf-8'))
        if held:
            return (rec.get('item'), rec.get('version')) if rec.get('value') == 'hold' else ()
        return str(rec.get('item') or ''), str(rec.get('value') or '')
    except (AttributeError, OSError, ValueError):
        return '', ''


def refused(cfg, root, items, held=()):
    """[(record name, reason)] for each record the reader will not honour now, for the page. Reads only; no sync. A hold
    on one of the `held` (item, version) is working, not unused: holding takes the card off the list of what waits."""
    store, ledger = approvals.open_store(cfg, root)
    if store is None:
        return []
    try:
        _ok, bad = approvals.read(store, ledger, cfg, items)
    except (FactoryError, OSError, ValueError) as e:
        return [('the store', "the owner's records cannot be read: %s" % e)]
    return [  # (a standing order or a typed answer is not a press on something waiting: the page says it as what it is)
        (name, why)
        for name, why in bad
        if why not in HIDDEN
        and not press_of(cfg, root, name)[0].startswith(NOT_PRESSES)
        and press_of(cfg, root, name, True) not in held
    ]
