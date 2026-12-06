"""An agent's own question. A job that cannot go on without the owner asks inside its run (`factory inbox ask`), which
only leaves the question in the run's own folder. After the run the runner files it as an inbox item with the run's
name, so the item is marked as a run's and no word of it can claim to be the owner's. The card then waits for that one
answer (the decision `flow.decide` takes from `asked`) and the other cards carry on. The owner's answer is a comment
on the item with the owner's record for exactly that comment; only then does the machine write it as a note on the
card, close the item with the note as its pointer and let the card go on. The note reaches the card's next run inside
an untrusted block."""

import hashlib
import json
import re
from pathlib import Path

from hostos import textio

from sfk import approvals, leaks
from sfk.common import FactoryError, maker

from . import answerwords as words
from . import store

QUESTION = 'question.json'
NOTE_MARK = '<!-- factory-card-note inbox/%d -->'


def ask(cfg, root, text, env):
    """Inside a run: leave the question in the run's own folder. Refuses outside a run, a second time in one run, and
    a secret (said in plain words, nothing kept)."""
    folder = env.get('FACTORY_RUN_DIR') or ''
    if not folder or not env.get('FACTORY_AGENT_RUN'):
        raise FactoryError(words.NO_RUN)
    path = Path(folder) / QUESTION
    if path.exists():
        raise FactoryError(words.ASKED_ONCE)
    text = str(text or '').strip()
    if not text:
        raise store.Withheld(store.words.EMPTY)
    if leaks.scan_text(text, leaks.terms(root), leaks.engine(cfg)):
        raise store.Withheld(store.words.WITHHELD)
    textio.write_text(path, json.dumps({'words': text}))
    return path


def file_question(gh, cfg, n, log, root='.'):
    """After a run of card `n`: file the question its run folder holds as an item of the run, once. The run's name is
    the folder's own name, set by the runner when it started the run."""
    folder = Path(log).parent if log else None
    path = folder / QUESTION if folder else None
    if not path or not path.is_file():
        return None
    try:
        text = json.loads(path.read_text(encoding='utf-8')).get('words')
        item = store.write(gh, cfg, text, 'run', kind='question', card=str(n), run=folder.name, root=root)
    except (OSError, ValueError, AttributeError):
        return None
    except store.Withheld:
        gh.comment(n, 'Factory: %s' % words.NOT_KEPT)
        return None
    finally:
        try:
            path.unlink()
        except OSError:
            pass
    return item


def file_words(gh, cfg, n, text, run, root='.'):
    """The words a run of card `n` asks the owner, kept as the card's own question; None when they hold a secret."""
    try:
        return store.write(gh, cfg, text, 'run', kind='question', card=str(n), run=run, root=root)
    except store.Withheld:
        gh.comment(n, 'Factory: %s' % words.NOT_KEPT)
        return None


def inert(text):
    """The words without angle brackets, so no mark in them can act beside one of the machine's own."""
    return re.sub(r'[<>]', '', str(text))


def sentence_of(row):
    return inert(' '.join(store.unquoted(row['words']).split()))[:300]


def open_question(gh, cfg, n):
    """The newest question of card `n` that has no answer yet, or None."""
    rows = [r for r in store.items(gh, cfg, kind='question', card=str(n)) if r['state'] != 'closed']
    return rows[-1] if rows else None


def asked(gh, cfg, n):
    """The sentence a parked card says, or '' when no question of its own waits. The card's decision carries it."""
    row = open_question(gh, cfg, n)
    return words.ASKED % leaks.safe(sentence_of(row), 300) if row else ''


def answer_comments(gh, cfg, row):
    """The comments of the item that the machine did not write: each could be an answer. The runner's account carries
    the command's own answer, so only the machine's account and the run's own mark are left out."""
    return [
        c
        for c in gh.comments(row['n'])
        if ((c.get('user') or {}).get('login') or '').lower() != maker(cfg) and not store.RUN.search(c.get('body', ''))
    ]


def answer_words(comment):
    """What the owner said in an answer comment: its quoted lines, without the line that says what the comment is."""
    text = store.unquoted(comment.get('body') or '').strip()
    return inert(text[len(store.ANSWER) :] if text.startswith(store.ANSWER) else text).strip()


def hash_of(text):
    return hashlib.sha256(str(text).encode()).hexdigest()[:12]


def items(gh, cfg, root):
    """Page items for each answer written to an open question: the owner's record on it is what makes it the answer."""
    out = []
    for row in store.items(gh, cfg, kind='question'):
        if row['state'] == 'closed':
            continue
        for c in answer_comments(gh, cfg, row):
            item = {
                'item': approvals.item('inbox', row['n'], hash_of(c.get('body'))),
                'title': words.ANSWER_TITLE % int(row['card'] or 0),
                'version': str(c.get('id')),
                'values': ['approve', 'drop'],
            }
            said = ' '.join(answer_words(c).split())[:300]
            out.append(dict(item, sentence=words.ANSWER_ITEM % (int(row['card'] or 0), leaks.safe(said, 300))))
    return out


def apply(gh, cfg, root, rec, out=print):
    """The owner's record for one answer comment: write the card's note, close the item with it, and write the choice
    that lets the runner release the card. Each step is checked before it is taken, so a pass that stopped half way is
    finished by the next. Returns what was done, in words, or '' when the record is for nothing now."""
    from sfk import (
        decisions,
        flow,
    )  # (here: the core takes this module's names, so it cannot be imported by them first)

    parts = rec['item'].split('/')
    if len(parts) != 3 or rec['value'] != 'approve':
        return ''
    n = int(parts[1])
    rows = [r for r in store.items(gh, cfg, kind='question') if r['n'] == n]
    comment = next((c for c in gh.comments(n) if str(c.get('id')) == rec['version']), None)
    if not rows or not comment:
        return ''  # the item or the comment is gone: nothing the owner approved is here
    row, card = rows[0], int(rows[0]['card'] or 0)
    mark = NOTE_MARK % n
    me = gh.login()
    if not any(mark in (c.get('body') or '') and (c.get('user') or {}).get('login') == me for c in gh.comments(card)):
        answer = answer_words(comment)
        gh.comment(card, '%s\n\n%s\n\n%s' % (words.NOTE % n, store.quoted(leaks.safe(answer, 1000)), mark))
    if row['state'] != 'closed':
        store.close_with(gh, n, 'note:%d' % card)
    st = flow.read_state(gh.comments(card), cfg['accounts']['runner'])[1]  # the card's record is the runner's
    if st.get('parked'):  # the card's release is the runner's own step, which reads this one choice
        decisions.write_choice(gh, card, 'retry', decisions.park_mark(card, st))
    done = 'the owner answered the question of card #%d' % card
    out(done)
    return done


def for_card(gh, cfg, n):
    """The block for the card's next run: each answered question of this card as data, or ''."""
    rows = []
    for item in store.items(gh, cfg, kind='question', card=str(n)):
        mark = NOTE_MARK % item['n']
        notes = [
            c['body']
            for c in gh.comments(n)
            if mark in c.get('body', '') and (c['user'] or {}).get('login', '').lower() == maker(cfg)
        ]
        if item['state'] == 'closed' and item['pointer'] == 'note:%d' % int(n) and notes:
            answer = '\n'.join(re.findall(r'(?m)^> ?(.*)$', notes[-1]))
            rows.append({'question': sentence_of(item), 'answer': ' '.join(answer.split())[:1000]})
    if not rows:
        return ''
    from sfk import agents  # (the core's one fence for untrusted data; here, as the core imports this module)

    return '\n\n%s\n%s' % (words.BLOCK, agents.fenced(rows))
