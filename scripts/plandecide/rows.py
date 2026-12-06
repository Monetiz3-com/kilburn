"""A table of a functional specification, one requirement for each row. A row reads alone as
`Tier: Silver | Discount: 2%` (its header names its cells); the header and the rule line under it are no requirement.
A table made into one unit before this (a whole-table requirement with its id, kept in the document's sidecar) stays as
it was, so no card of it reopens at the upgrade: its rows are new requirements that carry the mark `row of R-n` while
it is live, and its own PRD line takes a counter, `edits N`, in its `(spec: ...)` tail each time its table changes, so
a table edit reopens its cards once and a second look changes nothing. It retires once no task of a wave cites it."""

import re

RULE = re.compile(r'^\s*\|?[\s:|-]+\|?\s*$')  # the line under a table's heading row: `|---|---|`


def cells(line):
    """The cells of one table line, stripped."""
    body = line.strip()
    body = body[1:] if body.startswith('|') else body
    body = body[:-1] if body.endswith('|') else body
    return [c.strip() for c in body.split('|')]


def row_texts(lines):
    """[text] for each body row of a table given as its lines (the rule included), or None when it has no header with
    two cells, no rule line under it or no body row: such a table stays one unit, as before."""
    if len(lines) < 3 or RULE.match(lines[0]) or not RULE.match(lines[1]):
        return None
    head = cells(lines[0])
    if len(head) < 2:
        return None
    out = []
    for line in lines[2:]:
        if not RULE.match(line):
            row = cells(line)
            out.append(
                ' | '.join(
                    ('%s: %s' % (head[i], c) if i < len(head) and head[i] else c).strip() for i, c in enumerate(row)
                )
            )
    return out or None


def whole(lines):
    """The text of a table as one unit, the way it was made before rows were units: its rows joined by ` ; `."""
    return ' '.join(' ; '.join(x for x in lines if not RULE.match(x)).split())


def is_legacy(entry):
    """A live sidecar entry that holds a whole table (made before rows were units) rather than a row."""
    return not entry.get('retired') and (entry.get('legacy_table') or entry['text'].lstrip().startswith('|'))


def carry(legacy, tables, entries, cited, digest):
    """(entries for the legacy units, which of them are retired): each live whole-table entry of `legacy`, in the order
    of its heading, with the table that came out of the document at the same place (`tables`: {heading, whole, units}
    where `units` are the positions of its rows in `entries`). A table that is gone, or whose id no task cites, retires.
    Else the entry stays as it was (its text frozen) with `rows` (the ids of its rows) and a counter `edits` that goes
    up by one whenever the table's text differs from what it was when last seen (`seen`: a row edited, added or deleted,
    or the header changed: once for the table, not once for each row). Each row of a live one is marked `of`."""
    out, taken = [], {}
    for e in legacy:
        heading = re.sub(r' #\d+$', '', e['anchor'])
        nth = taken[heading] = taken.get(heading, -1) + 1
        mine = [t for t in tables if t['heading'] == heading]
        table = mine[nth] if nth < len(mine) else None
        if table is None or e['id'] not in cited:
            out.append(dict(e, retired=True))
            continue
        now = digest(table['whole'])
        seen = e.get('seen', e['hash'])
        rows = [entries[i]['id'] for i in table['units']]
        for i in table['units']:
            entries[i]['of'] = e['id']
        out.append(dict(e, legacy_table=True, rows=rows, seen=now, edits=e.get('edits', 0) + (1 if now != seen else 0)))
    return out


def mark(entry):
    """The words after the anchor in a unit's `(spec: ...)` tail: `; row of R-3` for a row of a live whole-table unit,
    `; edits 2` for a whole-table unit whose table was edited twice since the rows became units."""
    if entry.get('of'):
        return '; row of %s' % entry['of']
    return '; edits %d' % entry['edits'] if entry.get('edits') else ''


def row_of(line):
    """The id of the whole-table unit a PRD line is a row of ('' for any other line)."""
    m = re.search(r'\(spec: [^)]*; row of (R-\d+)\)\s*$', line)
    return m.group(1) if m else ''
