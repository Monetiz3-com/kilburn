"""What the documents of a project say about the state of a task or a requirement: the states a line gives, and the
places where two documents disagree about one id. Read by adoption; nothing here touches the repository."""

import re
import unicodedata

STATE_WORDS = ('done', 'landed', 'merged', 'open', 'blocked', 'in progress', 'not started', 'dropped')
ID_TOKEN = re.compile(r'\b(?:[A-Z]{1,5}-\d+|T\d+)\b')


def state_of(line, ident=''):
    """The state a line gives in a status position, or ''. A word inside a sentence ("users can mark a task as done")
    is not one: the state is a table cell of its own, a word at the end of the line after a colon or a dash, one in
    brackets or parentheses, or what the id itself is said to be ("T4 is still open", "REQ-1 landed")."""
    low = ''.join(c for c in line.lower() if c == '|' or c not in '*_`~\ufe0f' and unicodedata.category(c)[0] != 'S')
    low = low.strip().rstrip('.')  # emphasis and a mark before the word (bold, a tick, an emoji) are not the word
    cells = [c.strip() for c in low.split('|')] if low.startswith('|') else []
    for w in STATE_WORDS:
        after_id = r'%s\W*(?:(?:is|was|are|now|still|currently)\s+)*%s$' % (re.escape(ident.lower()), re.escape(w))
        if (
            w in cells
            or re.search(
                r'(?:[:\u2013\u2014(\[]|\s-)\s*%s\W*$' % re.escape(w), low
            )  # a hyphen is a dash only after a space
            or (ident and re.search(after_id, low))
        ):
            return w
    return ''


def doc_states(text):
    """{id: state word} for each line of a document that names one task or requirement id and gives one state."""
    out = {}
    for line in text.splitlines():
        ids = set(ID_TOKEN.findall(line))
        state = state_of(line, next(iter(ids))) if len(ids) == 1 else ''
        if state:
            out[ids.pop()] = state
    return out


def document_disagreements(texts):
    """Where two documents give one id two different states: [{'doc': 'a vs b', 'names': 'T4: done vs open'}]. One pass:
    each document's states go into an index by id, so the work grows with the documents and never with their pairs."""
    seen = {}
    for path in sorted(texts):
        for ident, state in doc_states(texts[path]).items():
            seen.setdefault(ident, {}).setdefault(state, path)  # the first document in name order that says it
    out = []
    for ident in sorted(seen):
        by_state = sorted(seen[ident].items(), key=lambda kv: kv[1])
        for i, (sa, a) in enumerate(by_state):
            for sb, b in by_state[i + 1 :]:
                out.append({'doc': '%s vs %s' % (a, b), 'names': '%s: %s vs %s' % (ident, sa, sb)})
    return sorted(out, key=lambda d: (d['doc'], d['names']))
