"""`factory plan ids`: the making of requirement ids for a functional specification, which is not what decides whether a
plan lands (the plan check's guard, `sfk/functional.py`, is). `docs/plan/functional/<name>.md` is kept as given;
this splits it into units and gives each its requirement id, so that the chain that already follows a changed
requirement to its tasks, cards and approvals (`factory change impact`) follows a changed document too.

A unit is one list item, one paragraph, or one table (its rows kept, joined by `;`), under a heading; a fenced block
belongs to the unit before it; a part that cannot be placed (a fenced block with nothing before it, one never closed)
is named, and the plan check refuses the document until its own `<name>.not-requirements.json` says the part is not a
requirement. A unit's anchor is the heading path and its place among the units under that heading. Each unit becomes
one line of the Master PRD, `- R-7: <text> (spec: <file> > <anchor>)`.
`<name>.ids.json` beside the document keeps what was made: the document's hash (what the plan check compares) and
each unit's id, anchor and a short hash of its text, so a second run gives the same ids. The same text keeps its id
wherever it moved to; the same anchor keeps its id when the text changed (the PRD line changes, which is what marks
the requirement as changed); a unit that is gone is retired, and an id is never given twice."""

import hashlib
import json
import re
from pathlib import Path

from chatstart import filesafe  # every file written into the project goes through it

from sfk import plan
from sfk.common import FactoryError
from sfk.functional import DIR, NOT_REQUIREMENTS, acknowledged, document_hash

ITEM = re.compile(r'^\s{0,3}(?:[-*+]|\d+[.)])\s+(.*)$')
HEADING = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
ID = re.compile(r'R-(\d+)')


def digest(text):
    return hashlib.sha1(text.encode()).hexdigest()[:10]


ROW = re.compile(r'^\s*\|')
RULE = re.compile(r'^\s*\|?[\s:|-]+\|?\s*$')  # the line under a table's heading row: `|---|---|`


def parts(text):
    """([(anchor, text)], [(first line, last line, why)]) of a document: its units in order, and every part that could
    not be placed. A unit is a list item or a paragraph; a table is one unit, its rows kept as given and joined by `;`;
    a fenced block belongs to the unit before it under the same heading, so a change in the block changes that unit.
    A fenced block with no unit before it, or one that is never closed, is named, never dropped without a word."""
    out, lost, path, count, block, rows = [], [], [], {}, None, None
    fence, mine = None, False  # where the open fence began; whether a unit under this heading is there to take it

    def close():
        nonlocal block, rows, mine
        for lines, sep in ((block, ' '), (rows, ' ; ')):
            if lines:
                anchor = ' > '.join(path) or '(top)'
                count[anchor] = count.get(anchor, 0) + 1
                out.append(('%s #%d' % (anchor, count[anchor]), ' '.join(sep.join(lines).split())))
                mine = True
        block = rows = None

    held = []
    for n, line in enumerate(text.splitlines(), 1):
        head, item = HEADING.match(line), ITEM.match(line)
        if line.lstrip().startswith('```'):
            if fence is None:
                close()
                fence, held = n, []
            else:
                if mine:
                    out[-1] = (out[-1][0], out[-1][1] + ' [' + ' ; '.join(held) + ']' if held else out[-1][1])
                else:
                    lost.append((fence, n, 'a fenced block with no sentence before it under its heading'))
                fence = None
        elif fence is not None:
            held += [line.strip()] if line.strip() else []
        elif ROW.match(line):
            if block:
                close()
            rows = (rows or []) + ([] if RULE.match(line) else [' '.join(line.split())])
        elif head or item or not line.strip() or line.lstrip().startswith(('---', '***')):
            close()
            if head:
                path[:] = path[: len(head.group(1)) - 1] + [head.group(2)]
                mine = False
            if item:
                block = [item.group(1)]
        else:
            if rows:
                close()
            block = (block or []) + [line.strip()]
    close()
    if fence is not None:
        lost.append(
            (fence, len(text.splitlines()), 'a fenced block that is never closed, so what follows it was not read')
        )
    return out, lost


def assign(old, found, first):
    """The sidecar's entries for a document: `old` the entries it had ({id, anchor, hash, text, retired}), `found` the
    units now, `first` the first number not yet used anywhere. A unit keeps the id of an old unit with the very same
    text (wherever it moved to), else of the old unit at its anchor (its text changed); otherwise it is new. Entries
    of units that are gone stay, marked retired."""
    live = [e for e in old if not e.get('retired')]
    given = [None] * len(found)
    for i, (_, text) in enumerate(found):  # the same words first, in order, so an inserted unit moves no id
        e = next((x for x in live if x['hash'] == digest(text)), None)
        if e:
            live.remove(e)
            given[i] = e
    for i, (anchor, _) in enumerate(found):  # then the same place: the unit was edited
        e = next((x for x in live if x['anchor'] == anchor), None) if given[i] is None else None
        if e:
            live.remove(e)
            given[i] = e
    out = []
    for (anchor, text), e in zip(found, given):
        if e is None:
            e, first = {'id': 'R-%d' % first}, first + 1
        out.append({'id': e['id'], 'anchor': anchor, 'hash': digest(text), 'retired': False, 'text': text})
    return out + [dict(e, retired=True) for e in old if e['id'] not in {x['id'] for x in out}]


def line_of(entry, name):
    """The PRD line of an entry: retired ones say so before the colon, where the plan check reads it."""
    mark = ' (retired)' if entry['retired'] else ''
    return '- %s%s: %s (spec: %s/%s.md > %s)' % (entry['id'], mark, entry['text'], DIR, name, entry['anchor'])


def used(prd_text, sidecars):
    """The most used requirement number, in the PRD and in every sidecar."""
    nums = [int(n) for n in re.findall(r'^[\s\-*|]*\**R-(\d+)', prd_text, re.M)]
    return max(nums + [int(e['id'][2:]) for s in sidecars for e in s], default=0)


def sidecars_of(root):
    """{document name: its entries} for every sidecar under the functional folder."""
    out = {}
    for p in sorted((Path(root) / DIR).glob('*.ids.json')):
        try:
            out[p.name[: -len('.ids.json')]] = json.loads(p.read_text())['units']
        except ValueError:
            raise FactoryError('%s is not valid JSON; make the ids again with `factory plan ids`' % p) from None
    return out


def merged_prd(prd_text, name, entries):
    """The PRD text with the lines of one document's units made or changed: a line that exists is replaced in place,
    a new one goes at the end of the marked section."""
    lines = prd_text.split('\n')
    marks = [
        i
        for i, x in enumerate(lines)
        if x.strip() in ('<!-- factory-requirements:%s -->' % w for w in ('begin', 'end'))
    ]
    if len(marks) != 2:
        raise FactoryError('docs/program/PRD.md has no requirements section (copy templates/plan/prd.md)')
    fresh = []
    for e in entries:
        at = next((i for i in range(marks[0] + 1, marks[1]) if re.match(r'[\s\-*|]*\**%s\b' % e['id'], lines[i])), None)
        if at is None:
            fresh.append(line_of(e, name))
        else:
            lines[at] = line_of(e, name)
    lines[marks[1] : marks[1]] = fresh
    return '\n'.join(lines)


def left_out(text):
    """[(first line, last line, why, hash)] of the parts of a document that could not be placed: the hash is of their
    words, so that a file beside the document can say, part by part, that they are not requirements."""
    lines = text.splitlines()
    return [(a, b, why, digest(' '.join(' '.join(lines[a - 1 : b]).split()))) for a, b, why in parts(text)[1]]


def make(root, name, text, out=print):
    """`factory plan ids` for the document `name` (a file in the functional folder) with `text`: the new sidecar and
    PRD text and the parts that could not be placed as `(entries, prd_text, left)`, nothing written. Prints what is
    new, changed and retired, and names every part left out."""
    from sfk.plan import master_collision  # it imports this module's neighbours

    if why := master_collision(root):  # the owner's own file where the master document goes
        raise FactoryError(why)
    prd_path = Path(root) / 'docs/program/PRD.md'
    prd = prd_path.read_text() if prd_path.is_file() else ''
    sides = sidecars_of(root)
    old = sides.get(name, [])
    first = used(prd, sides.values()) + 1
    found, left = parts(text)[0], left_out(text)
    entries = assign(old, found, first)
    before = {e['id']: e for e in old}
    for e in entries:
        was = before.get(e['id'])
        word = 'new' if not was else 'retired' if e['retired'] and not was['retired'] else ''
        word = word or ('changed' if was['hash'] != e['hash'] and not e['retired'] else '')
        if word:
            out('%s %s' % (e['id'], word))
    said = acknowledged(Path(root) / DIR / (name + '.md'))
    for first_line, last_line, why, h in left:
        out(
            'lines %d to %d were not made into a requirement: %s%s'
            % (first_line, last_line, why, ' (said not to be)' * (h in said))
        )
    return entries, merged_prd(prd, name, entries), [x for x in left if x[3] not in said]


def write(root, name, entries, prd_text):
    side = json.dumps({'document': document_hash(Path(root) / DIR / (name + '.md')), 'units': entries}, indent=1)
    filesafe.write(root, '%s/%s.ids.json' % (DIR, name), side + '\n')
    filesafe.write(root, 'docs/program/PRD.md', prd_text)


def make_ids(root, file, out=print, most=None):
    """`factory plan ids <file>`: store a functional specification as given under docs/plan/functional/ and give each
    of its units a requirement id, writing the sidecar and the Master PRD lines. Everything is worked out before
    anything is stored or printed, so a refusal leaves no trace; then it prints what is new, changed and retired."""
    if not file or not Path(file).is_file():
        raise FactoryError('give the functional specification to read: factory plan ids <file>')
    home = Path(root) / DIR / Path(file).name
    if why := plan.pattern_unmatched(Path(file).read_text(), most):
        raise FactoryError(why)  # before anything is made or stored
    said = []
    entries, prd, unsaid = make(root, home.stem, Path(file).read_text(), said.append)
    if Path(file).resolve() != home.resolve():
        filesafe.write(root, '%s/%s' % (DIR, home.name), Path(file).read_bytes())  # as given, byte for byte
    write(root, home.stem, entries, prd)
    said += [
        'plan ids: %d requirement(s) in %s' % (len([e for e in entries if not e['retired']]), home.relative_to(root))
    ]
    for _, _, _, h in unsaid:
        said.append(
            'plan check refuses this document until it is said, in %s.%s, that these lines are not requirements: '
            '{"parts": [{"hash": "%s", "why": "the reason, in words"}]}, then run `factory plan ids` again'
            % (home.relative_to(root).with_suffix(''), NOT_REQUIREMENTS, h)
        )
    for line in said:
        out(line)
