"""The store of the inbox: one GitHub issue under one label for each thing the owner said. The words are kept as said
and are untrusted for ever: every line is quoted when it is written, so no line of them can act as one of the
factory's own marks. Who wrote an item is told from the account and from a mark of the machine's own account, never
from the item's text."""

import hashlib
import json
import re

from sfk import inboxrules, leaks
from sfk.common import maker, makers, now

from . import words

LABEL = 'factory-inbox'
MARK = re.compile(r'^Inbox item: (\S+)\s*$', re.M)
RUN = re.compile(r'<!-- factory-inbox-run (\S+) card=(\S*) -->')  # a comment of the machine's own account
PROPOSAL = re.compile(r'<!-- factory-inbox-proposal (\{.*\}) -->')
POINTER = re.compile(r'<!-- factory-inbox-closed (\S+) -->')
REFUSED = re.compile(r'<!-- factory-inbox-refused (\S+) -->')
SAID = re.compile(r'^## Said\n(.*?)\n\n', re.S | re.M)


ANSWER = 'Answer from the owner:'  # first line of a comment that answers a run's question; the words follow, quoted


class Withheld(Exception):
    """The words are not kept, for the plain reason in the message."""


def quoted(text):
    return '\n'.join('> ' + ln for ln in str(text).split('\n'))


def unquoted(text):
    return '\n'.join(ln[2:] if ln.startswith('> ') else ln for ln in str(text).split('\n'))


def write(gh, cfg, words_said, heard_by, kind='', card='', run='', root='.'):
    """Keep what was said as one item; its number. Words that hold a secret are not kept (Withheld). The same words
    said twice within a minute are one item."""
    text = str(words_said or '').strip()
    if not text:
        raise Withheld(words.EMPTY)
    if leaks.scan_text(text, leaks.terms(root), leaks.engine(cfg)):
        raise Withheld(words.WITHHELD)
    for row in items(gh, cfg):
        if unquoted(row['words']) == text and row['age_hours'] < 1 / 60 and row['state'] != 'closed':
            return row['n']
    at = now().strftime('%Y-%m-%dT%H:%M:%SZ')
    ident = hashlib.sha1((text + at).encode()).hexdigest()[:8]
    body = '## Said\n%s\n\nHeard by: %s\nSaid at: %s\nInbox item: %s\n' % (
        quoted(text),
        leaks.safe(heard_by, 40),
        at,
        ident,
    )
    n = gh.create_issue(leaks.safe(text, 60), body, [LABEL])['number']
    if run:  # a run's question: its name and card are the machine's own mark, so no text of the item can claim them
        gh.comment(n, 'Factory: asked by a run.\n<!-- factory-inbox-run %s card=%s -->' % (run, card))
    return n


def age_hours(issue):
    made = issue.get('created_at')
    if not made:
        return 0.0
    from datetime import datetime, timezone

    then = datetime.strptime(made, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    return max((now() - then).total_seconds() / 3600, 0.0)


def mark_of(gh, cfg, n, rx):
    """The newest comment on item `n` that matches `rx` (its groups), or None, from an account that makes marks: the
    machine's own for everything it decides; the runner's too for a run's own mark, which a run writes under the
    runner's sign-in and which only says whose question an item is. The runner is also the account agents use in
    practice mode, so its word never proposes, refuses or closes anything: a forged run's question can hold a card until
    the owner answers; it can propose nothing."""
    ours = makers(cfg) if rx is RUN else {maker(cfg)} - {''}
    found = None
    for c in gh.comments(n):
        if ((c.get('user') or {}).get('login') or '').lower() in ours:
            m = rx.search(c.get('body') or '')
            if m:
                found = m
    return found


def items(gh, cfg, kind='', card=''):
    """The inbox items, oldest first, as rows: number, id, kind, state, age in hours, provenance, the run and card of a
    run's question, the words (quoted), the proposal and the pointer it closed with."""
    rows = []
    for issue in sorted(gh.issues_all(LABEL), key=lambda i: i['number']):
        m = MARK.search(issue.get('body') or '')
        if not m:
            continue
        n = issue['number']
        ran = mark_of(gh, cfg, n, RUN)
        prop = mark_of(gh, cfg, n, PROPOSAL)
        closed = mark_of(gh, cfg, n, POINTER)
        refused = mark_of(gh, cfg, n, REFUSED)
        try:
            proposal = json.loads(prop.group(1)) if prop else {}
        except ValueError:
            proposal = {}
        refusal = refused.group(1) if refused else ''
        if proposal and inboxrules.problem(cfg, proposal):  # a stored proposal is held to the same rules on every read
            proposal, refusal = {}, refusal or 'unfit'
        said = SAID.search(issue.get('body') or '')
        shut = issue.get('state', 'open') == 'closed'
        row = {
            'n': n,
            'id': m.group(1),
            'kind': 'question' if ran else proposal.get('kind', ''),
            'state': 'closed' if shut else 'waiting' if (ran or proposal or refusal) else 'open',
            'age_hours': age_hours(issue),
            'provenance': inboxrules.provenance(cfg, issue, ran),
            'run': ran.group(1) if ran else '',
            'card': ran.group(2) if ran else '',
            'words': said.group(1) if said else '',
            'proposal': proposal,
            'refused': refusal,
            'pointer': closed.group(1) if closed and shut else '',
        }
        if (not kind or row['kind'] == kind) and (not card or row['card'] == str(card)):
            rows.append(row)
    return rows


def close_with(gh, n, pointer):
    """Shut item `n`, with the pointer that says where it went (the machine's own mark, read back by the next pass)."""
    gh.comment(n, 'Factory: this item is closed (%s).\n<!-- factory-inbox-closed %s -->' % (pointer, pointer))
    gh.close_issue(n)


def answer(gh, cfg, n, text, root='.'):
    """The owner's words for a run's question `n`, kept as a comment. Where an agent could have written them under the
    owner's own sign-in they are not an answer until the owner's press (a record) says so; the page offers that."""
    if inboxrules.waiting_question(items(gh, cfg), n) is None:
        raise Withheld(words.NOT_ASKING)
    text = str(text or '').strip()
    if not text or leaks.scan_text(text, leaks.terms(root), leaks.engine(cfg)):
        raise Withheld(words.WITHHELD if text else words.EMPTY)
    gh.comment(n, '%s\n%s' % (ANSWER, quoted(text)))
    return words.answered()
