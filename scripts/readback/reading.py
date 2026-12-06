"""The read-back as data: the lines a builder wrote, each caller checked against main and the code map, and the files
the map says use the task's paths that the read-back named neither as a caller nor as unrelated. It decides nothing."""

import re

from plandecide import namelookup

LINE = re.compile(r'^\s*(?:[-*]\s*)?(ASSUMES|CALLER|UNRELATED):\s*(.*?)\s*$')
CALL = re.compile(r'^(\S+?):(\d+)\s+(\S+)$')
MOST = 40  # lines of each kind that are read; the rest are not


def read(text):
    """{'assumes': [(blocking, words)], 'callers': [(file, line, symbol, as written)], 'unrelated': [file],
    'odd': [lines of CALLER that do not read as `file:line symbol`]} from the words a run printed."""
    out = {'assumes': [], 'callers': [], 'unrelated': [], 'odd': []}
    for raw in str(text or '').splitlines():
        m = LINE.match(raw)
        if not m:
            continue
        kind, rest = m.groups()
        if kind == 'ASSUMES' and len(out['assumes']) < MOST:
            blocking = rest.upper().startswith('BLOCKING:')
            out['assumes'].append((blocking, rest[9:].strip() if blocking else rest))
        elif kind == 'CALLER' and len(out['callers']) + len(out['odd']) < MOST:
            c = CALL.match(rest)
            out['callers'].append((c.group(1), int(c.group(2)), c.group(3), rest)) if c else out['odd'].append(rest)
        elif kind == 'UNRELATED' and len(out['unrelated']) < MOST and rest.split():
            out['unrelated'].append(rest.split()[0])
    return out


def invented(callers, odd, show, rec_of):
    """[(line as written, why)] for each caller that is not what it says: the file is not on main, the line is past its
    end, or the file does not hold the name (`namelookup.resolve`: the map answers first, the file's words where the
    map has none). A file that could not be read is not called invented: nothing is refused on what was not seen."""
    bad = [(w, 'it is not written as file:line name') for w in odd]
    for path, line, sym, said in callers:
        text = show(path)
        if text is None:
            bad.append((said, 'the file is not on main'))
        elif not 1 <= line <= len(text.splitlines()):
            bad.append((said, 'the line is past the end of the file'))
        elif namelookup.resolve(rec_of(path) or {}, show, sym, path)[0] == 'absent':
            bad.append((said, 'the file does not hold that name'))
    return bad


def unnamed(importers, found):
    """The files the map says import the task's paths that the read-back named as neither a caller nor unrelated."""
    named = {c[0] for c in found['callers']} | set(found['unrelated'])
    return [p for p in importers if p not in named]
