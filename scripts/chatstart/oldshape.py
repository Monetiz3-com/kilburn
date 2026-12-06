"""The shapes of a real project's own plan, read by `oldplan take` and `plan ids`: a table whose rows carry ids is read
as rows (the id column is the old id), prose around such a table is not made into requirements, an HTML anchor and a
heading are never requirements, a line too long to be one requirement is quoted at its first sentence with a pointer to
its line, and everything the reader did not take whole is reported in one run: five lines and a count on the screen, the
whole list in a file. It reads and words; what is refused and written is decided in `planconvert` and the core."""

import re

from . import filesafe

MOST_ITEM = 2000  # characters in one requirement; a longer line is cut at its first sentence
CUT = 300  # characters of a long line that are quoted
LIST_FILE = '.factory/work/oldplan-lines.txt'  # the kit's own untracked folder: the whole list of lines not taken whole
HEAD = re.compile(r'\s{0,3}(#{1,6})\s+(.*?)\s*$')
ANCHOR = re.compile(r'\s*(?:<[^>]*>\s*)+$')  # a line of nothing but HTML tags: `<a id="x"></a>`
ITEM = re.compile(r'\s*(?:[-*+]|\d+[.)])\s')
RULE = re.compile(r'\s*\|?[\s:|-]*-[\s:|-]*$')
ID_HEAD = re.compile(
    r'(?:(?:task|req(?:uirement)?|story|ticket|item|issue|epic)[\s_-]*)?(id|ref|key|no\.?|number|#)', re.I
)
TOKEN = re.compile(r'[\w.:/-]{1,40}$')
ADDR = re.compile(r'\]\((?:[^()]|\([^()]*\))*\)')
KIT_ID = re.compile(r'\bR-\d+\b')
STATUS_HEAD = {'status', 'state', 'progress', 'resolution'}
CLOSED = {
    'closed',
    'done',
    'complete',
    'completed',
    'shipped',
    'merged',
    'resolved',
    'released',
    'cancelled',
    'canceled',
}


class Lines(list):
    """The lines of an old plan (`planconvert.read`), with the tables found in them: [{at, head, rows, bad}]."""

    tables = ()
    renamed = ()


def cells(line):
    """The cells of a table row, as written."""
    s = line.strip()
    s = s[1:] if s.startswith('|') else s
    s = s[:-1] if s.endswith('|') and not s.endswith('\\|') else s
    return [c.strip() for c in re.split(r'(?<!\\)\|', s)]


def plain(cell):
    """A cell's own words: no link, tag or emphasis round them."""
    return re.sub(r'<[^>]*>|[`*_]', '', re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', cell)).strip()


def looks_like_ids(j, rows):
    """True when column `j` of `rows` holds one distinct short word with a digit in it in every row."""
    col = [plain(c[j]) if j < len(c) else '' for c in rows]
    return bool(col) and all(TOKEN.match(x) and any(d.isdigit() for d in x) for x in col) and len(set(col)) == len(col)


def id_column(head, rows):
    """The column of ids: the one the header calls an id, else the first when each of its cells is one distinct short
    word with a digit in it; None when there is none."""
    named = [
        (m.group(1).lower() in ('#', 'no', 'no.', 'number'), j)
        for j, h in enumerate(head)
        if (m := ID_HEAD.fullmatch(plain(h))) and (m.group(1).lower() in ('id', 'ref') or looks_like_ids(j, rows))
    ]
    if named:
        return min(named)[1]  # a column called id, ref or key before one called #, no or number
    first = [plain(c[0]) if c else '' for c in rows]
    ok = first and all(TOKEN.match(x) and any(d.isdigit() for d in x) for x in first)
    return 0 if ok and len(set(first)) == len(first) else None


TICKED = re.compile(r'\s*[-*+]\s*\[[xX]\](?![\[(])')


def blanks_named(head, row, col):
    """The cells of `row` but its id, joined; a blank cell between two others says its column's heading and `(blank)`,
    so no neighbour's words stand in its place; blank cells at the end say nothing."""
    rest = [(n, c) for n, c in enumerate(row) if n != col]
    while rest and not rest[-1][1]:
        rest.pop()
    return ' | '.join(
        c or '%s (blank)' % (plain(head[n]) if n < len(head) and plain(head[n]) else 'column %d' % (n + 1))
        for n, c in rest
    )


def closed_rows(out, rows, state):
    """Mark the rows of a table whose status cell says closed or done: they are no requirements, they are for the
    evidence step. Returns how many."""
    n = 0
    for k in rows:
        cell = plain(cells(out[k][2])[state]) if state is not None and state < len(cells(out[k][2])) else ''
        words = re.findall(r'\w+', cell.lower())
        if '\u2705' in cell or (words and words[0] in CLOSED):
            out[k] = out[k][:4] + ('closed',)
            n += 1
    return n


def tidy(lines):
    """`lines` ([(number, raw, line, spans, kind)]) with the shapes of a real plan read: anchors, tables with ids and
    the prose round them marked, a table's rows rewritten as `| id | the rest |` with the id as the line's own."""
    out, tables, i = Lines(lines), [], 0
    for k, e in enumerate(out):
        if e[4] == 'text' and ANCHOR.match(e[1]):
            out[k] = e[:4] + ('anchor',)
        elif e[4] == 'text' and TICKED.match(e[1]):  # a ticked item is a closed task: no requirement
            out[k] = e[:4] + ('closed',)
    while i < len(out) - 1:
        e, nxt = out[i], out[i + 1]
        if (
            e[4] != 'text'
            or not e[1].lstrip().startswith('|')
            or not (nxt[1].lstrip().startswith('|') and RULE.match(nxt[1]))
        ):
            i += 1
            continue
        j = i + 2
        while j < len(out) and out[j][4] == 'text' and out[j][1].lstrip().startswith('|'):
            j += 1
        head, body = cells(e[2]), [cells(x[2]) for x in out[i + 2 : j]]
        col = id_column(head, body)
        state = next((n for n, h in enumerate(head) if plain(h).lower() in STATUS_HEAD), None)
        if col is None:  # a board with no ids: its header is no requirement, each row is one task
            out[i], out[i + 1] = (x[:4] + ('drop',) for x in (e, nxt))
            closed_rows(out, range(i + 2, j), state)
        if col is not None:
            out[i] = e[:4] + ('drop',)
            info = {'at': e[0], 'head': plain(head[col]) or 'first column', 'rows': j - i - 2, 'bad': []}
            for k in range(i + 2, j):
                row = cells(out[k][2])
                own, rest = (plain(row[col]) if col < len(row) else ''), blanks_named(head, row, col)
                if not own:
                    continue  # a row with no id of its own is read as the plain row it is
                if KIT_ID.fullmatch(own):
                    info['bad'].append(own)
                line = '| %s | %s |' % (own, rest)
                gone = [m.span() for m in ADDR.finditer(line)]
                spans = [(2, 2 + len(own))] + [
                    m.span()
                    for m in KIT_ID.finditer(line, 4 + len(own))
                    if not any(a < m.end() and m.start() < b for a, b in gone)
                ]
                out[k] = out[k][:2] + (line, spans, 'text' if rest else 'empty')
            info['closed'] = closed_rows(out, range(i + 2, j), state)
            tables.append(info)
        i = j
    if tables:  # prose round a registry is not a list of requirements; a list item and a table row still are
        for k, e in enumerate(out):
            if e[4] == 'text' and not ITEM.match(e[1]) and not e[1].lstrip().startswith('|') and e[1][:1] not in ' \t':
                out[k] = e[:4] + ('prose',)
    out.tables = tables
    return out


def cut(body, n, name):
    """`body` as it is quoted: a line of more than MOST_ITEM characters keeps its first sentence and says where the rest
    is (line `n` of the kept copy `name`); a shorter one is as it was."""
    if len(body) <= MOST_ITEM:
        return body, ''
    head = body[:CUT]
    stop = max((head.rfind(x) for x in ('. ', '? ', '! ', ' | ', '; ')), default=-1)
    head = head[: stop + 1] if stop > 40 else head[: head.rfind(' ')] if ' ' in head else head
    return head.rstrip(' |;') + ' …', ' (cut: %s characters; the whole line is line %d of %s)' % (
        format(len(body), ','),
        n,
        name,
    )


def survey(lines, pieces):
    """{'cut': [(line, characters)], 'prose': [line], 'anchor': [line], 'empty': [line], 'tables': [...]} of read lines:
    what was not taken whole, with the table counts (rows, taken, left)."""
    got = {'cut': [], 'prose': [], 'anchor': [], 'empty': [], 'closed': [], 'ticked': [], 'tables': []}
    for n, raw, line, spans, kind in lines:
        if kind == 'closed' and TICKED.match(raw):  # a ticked item, not a table row that says done
            got['ticked'].append(n)
        elif kind in ('prose', 'anchor', 'empty', 'closed'):
            got[kind].append(n)
        elif kind == 'text' and len(body := pieces(line, spans)[2]) > MOST_ITEM:
            got['cut'].append((n, len(body)))
    for t in getattr(lines, 'tables', ()):
        left = [n for n, _, _, _, k in lines if k in ('empty', 'closed') and t['at'] < n <= t['at'] + t['rows'] + 1]
        got['tables'].append(dict(t, taken=t['rows'] - len(left), left=len(left)))
    return got


def few(numbers):
    """Five line numbers and a count of the rest."""
    more = len(numbers) - 5
    return ', '.join(map(str, numbers[:5])) + (' and %d more' % more if more > 0 else '')


def report(got, name):
    """([the sentences the owner reads], [the whole list, a line for each]) of what `survey` found; both empty when the
    plan held nothing that was not taken whole."""
    out, full = [], []
    for t in got['tables']:
        out.append(
            'Table at line %d, ids in "%s": %d rows, %d taken, %d left (a row with an id and nothing else makes no '
            "requirement); each row keeps its own id beside the kit's."
            % (t['at'], t['head'], t['rows'], t['taken'], t['left'])
        )
    if got['cut']:
        out.append(
            '%d %s longer than %s characters (a table row or a paragraph is no item to cut): taken as the first '
            'sentence and a pointer to the line in %s, where the rest stays: line(s) %s.'
            % (
                len(got['cut']),
                'line is' if len(got['cut']) == 1 else 'lines are',
                format(MOST_ITEM, ','),
                name,
                few([n for n, _ in got['cut']]),
            )
        )
        full += ['line %d: %s characters, taken as its first sentence and a pointer' % x for x in got['cut']]
    for key, one, what in (
        (
            'prose',
            'line of prose round a table of ids is not taken: it is not a list of requirements',
            'lines of prose round a table of ids are not taken: they are not a list of requirements',
        ),
        (
            'empty',
            'table row has an id and nothing else, so it makes no requirement',
            'table rows have an id and nothing else, so they make no requirement',
        ),
        (
            'anchor',
            'line holds only an HTML anchor: never a requirement',
            'lines hold only an HTML anchor: never a requirement',
        ),
        (
            'closed',
            'table row says closed or done: it is no requirement, it is for `oldplan evidence`',
            'table rows say closed or done: they are no requirements, they are for `oldplan evidence`',
        ),
        (
            'ticked',
            'ticked item is no requirement: it is for `oldplan evidence`',
            'ticked items are no requirements: they are for `oldplan evidence`',
        ),
    ):
        if got[key]:
            n = len(got[key])
            out.append('%d %s: line%s %s.' % (n, one if n == 1 else what, 's' * (n != 1), few(got[key])))
            full += ['line %d: %s' % (n, what.split(':')[0]) for n in got[key]]
    return out, full


def keep_list(root, full):
    """Write the whole list in the kit's own untracked folder; a list of nothing writes nothing."""
    if full:
        filesafe.write(root, LIST_FILE, '\n'.join(full) + '\n')


def renumber(lines, pieces):
    """`lines` with the second and later uses of an old id given an id of their own (`T1` again becomes `T1-2`): the
    line carries the new id as its own, and `.renamed` lists (old id, new id, line) for the owner to read first."""
    seen, taken, renamed = {}, {pieces(x[2], x[3])[1] for x in lines if x[4] == 'text'}, []
    out = Lines(lines)
    out.tables = lines.tables
    for k, (n, raw, line, spans, kind) in enumerate(lines):
        own = pieces(line, spans)[1] if kind == 'text' else ''
        if not own:
            continue
        seen[own] = seen.get(own, 0) + 1
        if seen[own] > 1:
            new = '%s-%d' % (own, seen[own])
            while new in taken:
                new += 'x'
            taken.add(new)
            a, b = next(x for x in spans if line[x[0] : x[1]] == own)
            d = len(new) - len(own)
            spans = [(a, a + len(new))] + [(x, y) if x < b else (x + d, y + d) for x, y in spans if (x, y) != (a, b)]
            out[k] = (n, raw, line[:a] + new + line[b:], spans, kind)
            renamed.append((own, new, n))
    out.renamed = renamed
    return out


def under(text, heading):
    """(`text` with every line outside the section under `heading` made empty, the section's first and last line), so
    that the numbers of the lines stay the file's own; None when the file has no such heading. The section runs to the
    next heading of its own level or a higher one."""
    lines = text.splitlines()
    heads = [
        (n, len(m.group(1)), m.group(2).strip().strip('#').strip()) for n, x in enumerate(lines) if (m := HEAD.match(x))
    ]
    start = next((i for i, h in enumerate(heads) if h[2].lower() == heading.strip().lstrip('#').strip().lower()), None)
    if start is None:
        return None
    first = heads[start][0]
    last = next((h[0] - 1 for h in heads[start + 1 :] if h[1] <= heads[start][1]), len(lines) - 1)
    return '\n'.join(x if first <= n <= last else '' for n, x in enumerate(lines)) + '\n', (first + 1, last + 1)
