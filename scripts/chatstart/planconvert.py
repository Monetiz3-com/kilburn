"""An old plan and task list become Kilburn's plan, safely: the candidates are listed for the owner to confirm, a
read-only copy is kept, a document that is a status record, a Word, PDF or CSV file, a second file or a pattern that
matches nothing is refused before anything is stored, and the old task list is read as evidence. The code checks only
that each quoted line is in the named file; the verdict (exists, partly, nothing) is the chat's own judgement. It
reads, stores a copy and words; what lands is decided in the core."""

import contextlib
import json
import os
import re
import tempfile
import time
from pathlib import Path

from freshstart import oldids
from hostos import textio

from sfk.common import FactoryError

from . import filesafe, oldshape
from .handoff import strip

KEPT = 'docs/history/old-plan'
LIMIT = 150  # with no settings: more requirements than this is a status record (`plan_requirements_max` otherwise)
NAME = re.compile(r'(plan|roadmap|todo|tasks?|backlog|prd|spec|requirements?|status|milestones?|epics?)', re.I)
BOX = re.compile(r'^\s*[-*]\s*\[[ xX]\]', re.M)
SKIP = {'.git', 'node_modules', '.factory', 'history', 'vendor', 'venv', '.venv', '__pycache__', 'dist', 'build'}
TEXT = ('.md', '.markdown', '.txt', '.rst')
NOT_TEXT = {'.docx': 'a Word', '.doc': 'a Word', '.pdf': 'a PDF', '.csv': 'a CSV', '.xlsx': 'a spreadsheet'}
VERDICTS = ('exists', 'partly', 'nothing')
MOST_ITEM = oldshape.MOST_ITEM  # characters in one requirement: a longer line is cut at its first sentence
FEW = 5  # lines of a long list shown on the screen
KIT_ID = re.compile(r'\bR-\d+\b')  # the kit's own id shape: never left bare in an old text


LISTS = re.compile(r'(requirements?|constraints?)[\w.-]*\.txt|.*\.lock|.*-lock\.\w+', re.I)  # package lists: no plan
SIGNS = (  # what a plan looks like: each sign, its weight, and how many of it count (a table of tasks says most)
    (re.compile(r'^\s*\|\s*(?:task\s*|req\w*\s*)?(?:id|ref|key)\s*\|', re.I | re.M), 20, 25),
    (re.compile(r'^\s*\|[^\n]*\b(?:status|state)\b[^\n]*\|[ \t]*\n\s*\|[\s:|-]+\|', re.I | re.M), 20, 25),  # a board
    (re.compile(r'^#+\s.*\b[A-Z][A-Z0-9]*-\d+', re.M), 3, 25),
    (re.compile(r'\b(?:done|todo|in progress|blocked|backlog|milestone)\b', re.I), 1, 5),  # words any record has
    (BOX, 2, 25),
)


class Found(list):
    """What `look` found, the most plan-like first, and how many matched in all."""

    total = 0


def last_changes(root):
    """{path: the time of the last commit that touched it}, one pass over the history; {} outside a repository."""
    from sfk.common import run

    r = run(['git', 'log', '--name-only', '--format=@%ct', '--no-renames', '-z'], cwd=str(root))
    got, when = {}, 0
    for part in r.stdout.replace('\0', '\n').splitlines() if r.returncode == 0 else []:
        if part.startswith('@'):
            when = int(part[1:])
        elif part:
            got.setdefault(part, when)
    return got


def look(root, most=40, under=''):
    """The files that look like a plan or a task list, by name or by shape, in `under` (a folder of the project, or all
    of it), hidden folders too, the most plan-like first and then the newest by the last commit that touched each (the
    date of a fresh clone says nothing). A package list or a lock file is no plan. `.total` is how many matched."""
    if why := outside(root, Path(root, under, 'x')) if under else '':
        raise FactoryError('Give me a folder inside the project. ' + why)
    found, changed = [], last_changes(root)
    for here, dirs, files in os.walk(str(Path(root, under))):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            p, ext = Path(here, f), Path(f).suffix.lower()
            if (ext not in TEXT and ext not in NOT_TEXT) or p.is_symlink() or LISTS.fullmatch(f):
                continue
            try:
                st = p.stat()
                text = p.read_text(errors='replace', encoding='utf-8') if ext in TEXT and st.st_size < 2_000_000 else ''
            except OSError:
                continue
            if (
                NAME.search(Path(f).stem)
                or len(BOX.findall(text)) > 2
                or SIGNS[0][0].search(text)
                or SIGNS[1][0].search(text)
            ):  # or a task table
                rel = str(p.relative_to(root))
                when = changed.get(rel, st.st_mtime)
                score = sum(w * min(len(x.findall(text)), cap) for x, w, cap in SIGNS)
                found.append((score, when, rel, st.st_size, time.strftime('%d %B %Y', time.localtime(when))))
    out = Found((x[2], x[3], x[4]) for x in sorted(found, key=lambda x: (-x[0], -x[1]))[:most])
    out.total = len(found)
    return out


def listing(found):
    """What the owner is shown to confirm: each file with its size and date, and how many more there are."""
    if not found:
        return ['I found no file that looks like an old plan or task list. Tell me where it is, or say there is none.']
    total = getattr(found, 'total', len(found))
    cut = [
        'Showing %d of %d (the most plan-like first, then the newest). To narrow: factory oldplan look FOLDER.'
        % (len(found), total)
    ]
    out = (
        ['These files look like an old plan or task list:']
        + cut * (total > len(found))
        + ['  %s: %d KB, %s' % (p, s // 1024 + 1, d) for p, s, d in found]
    )
    return out + ['Which of them are the plan, and which the task list? Nothing is read until you say.']


def refusal(path, text, pattern='', limit=LIMIT):
    """The one sentence that refuses this document, or '' when it may be made into requirements."""
    return check(path, text, pattern, limit)[0]


def parts_of(prepared):
    """The units `plan ids` makes of the copy: each is one requirement."""
    from planning import requirement_ids

    return requirement_ids.parts(prepared)[0]


def check(path, text, pattern='', limit=LIMIT):
    """(the sentence that refuses this document or '', the copy `plan ids` is given): the number of requirements that
    is checked against the limit is the number of units of that copy, which is the number stored."""
    return inspect(path, text, pattern, limit)[:2]


def inspect(path, text, pattern='', limit=LIMIT, name='the old plan', renumber=False):
    """`check` and the lines it read (None when it read none): every reason is said in the one run, numbered."""
    whys, prepared, parsed = reasons(path, text, pattern, limit, name, renumber)
    return said_together(whys), prepared, parsed


def reasons(path, text, pattern, limit, name, renumber):
    """([every reason that stops the document, each with its lines], the copy `plan ids` is given, the lines read)."""
    ext = Path(path).suffix.lower()
    if ext in NOT_TEXT:
        return (
            [
                'This is %s file and Kilburn reads only plain text or markdown. Save it as one of those, or ask me to '
                'convert it.' % NOT_TEXT[ext]
            ],
            '',
            None,
        )
    if '\0' in text:
        return ['This file is not plain text, so I read nothing from it.'], '', None
    if why := oldids.pattern_refusal(text, pattern):
        return [why], '', None
    parsed = read(text, pattern)
    if renumber:
        parsed = oldshape.renumber(parsed, pieces)
    whys = [twice(text, pattern, parsed)]
    if clash := [x for t in parsed.tables for x in t['bad']]:
        whys.append(
            "Your plan's own ids look like the kit's (%s would mean two things): give them another shape, or ask "
            'me to number them afresh.' % clash[0]
        )
    heads = sum(x[4] == 'heading' for x in parsed)
    if heads > limit:
        whys.append(
            'This has %d headings, more than the %d requirements I read: it looks like a status record, so read '
            'it as evidence and write requirements from your answers.' % (heads, limit)
        )
    prepared = prepare(text, pattern, parsed, name)
    if (units := len(parts_of(prepared))) > limit:
        whys.append(
            'This looks like a status record (%d lines would each become a requirement, more than %d): read it as '
            'evidence and write requirements from your answers; or, if each line is one requirement, raise '
            '`plan_requirements_max` in the settings (a whole number up to 1,000); or take the rows under one '
            'heading, without changing a setting: factory oldplan take FILE --under "HEADING"; or cut the file into '
            'parts of fewer rows and give them in one run: factory oldplan take PART1 PART2.' % (units, limit)
        )
    return [x for x in whys if x], '' if any(whys) else prepared, parsed


def said_together(whys):
    """The reasons that stop a document, in one text: the one reason as it is, several numbered."""
    whys = [x for x in whys if x]
    if len(whys) < 2:
        return ''.join(whys)
    return 'I found %d things that stop this, and say them all now:\n%s' % (
        len(whys),
        '\n'.join('%d. %s' % (i, x) for i, x in enumerate(whys, 1)),
    )


def limit_of(value):
    """`plan_requirements_max` as a whole number from 1 to 1,000; the default when no settings say."""
    if value is None or value == '':
        return LIMIT
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 1000:
        raise FactoryError('plan_requirements_max must be a whole number from 1 to 1,000 (it is %r).' % (value,))
    return value


def outside(root, src):
    """Why this file may not be taken, or '': it is in the project's own folder and no part of its path is a link."""
    where, real = Path(os.path.abspath(src)), os.path.realpath(root)
    base = next((b for b in where.parents if os.path.realpath(b) == real), None)  # the project, by the file's spelling
    if base is None:
        return 'This file is outside the project folder. Copy it into the folder first, then give me that copy.'
    here = base  # links below it count; a link that leads back to the project itself is accepted on purpose
    for part in where.relative_to(base).parts:
        here = here / part
        if here.is_symlink():
            return 'This path goes through a link, and I do not follow links. Give me the file itself.'
    return ''


def scan(root, text):
    """The sentence that refuses a text holding a secret or a private name, naming the lines and never the text."""
    from sfk import leaks

    hits = leaks.scan_text(text, leaks.terms(root), leaks.engine(owner=True))
    if not hits:
        return ''
    lines, eng = text.splitlines(), leaks.engine(owner=True)
    at = sorted({n for _, v in hits for n, ln in enumerate(lines, 1) if v and v in ln})
    at = (
        at or [n for n, ln in enumerate(lines, 1) if leaks.scan_text(ln, leaks.terms(root), eng)][:10]
    )  # as it is found
    kinds = ' and '.join(sorted({'a private name' if k == 'name' else 'a secret' for k, _ in hits}))
    return (
        'This file holds %s (%s); I show none of it. Take it out, or add the name to your list. Nothing was stored.'
        % (
            kinds,
            'line ' + ', '.join(map(str, at[:10])) if at else 'the line is not known',
        )
    )


LEAD = re.compile(
    r'(\s*(?:(?:[-*+]|\d+[.)])(?=\s))?\s*(?:\[[ xX]\](?=\s)\s*)?)'
)  # a list marker and a box: all that stays outside the quotation; the rest, links and brackets too, goes inside it
SKIPPED = re.compile(r'\s*(?:[|:\s-]*|([*_-])\1{2,}\s*)$')  # a blank, a rule, a table's rule row: no requirement text
BARE = re.compile(r'\s*(?:[-*+]|\d+[.)])\s*$')  # a list marker with nothing after it
HEADING = re.compile(r'\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$')
QUOTED = 'from the old plan, quoted: \u201c%s\u201d'


def read(text, pattern):
    """[(number, line, kind, spans)] of an old plan with its hidden characters taken out and the kit's own marks
    escaped: `line` as the bounded reader of the owner's pattern gives it (an id written as a link is the id), `spans`
    the places in it where an old id is, `kind` 'text', 'heading' or 'keep' (a blank, a rule, a fenced block)."""
    text = strip(text.replace('<!--', '&lt;!--').replace('\u201c', '"').replace('\u201d', '"'))[0]
    out, fence = [], False
    for n, (raw, (line, spans)) in enumerate(zip(text.splitlines(), oldids.scan(text, pattern, KIT_ID.pattern)[1]), 1):
        mark = raw.lstrip().startswith('```')
        fence = fence != mark
        kind = 'keep' if fence or mark or SKIPPED.match(raw) else 'heading' if HEADING.match(raw) else 'text'
        out.append((n, raw, line, spans, kind))
    return oldshape.tidy(out)


def pieces(line, spans):
    """(the marker before the text, the line's own id or '', the text) of one line of an old plan: a table row is one
    line of text, its separators inside; an id only mentioned in the text is marked as it was written; a link, an image
    or a bracket stays whole inside the text."""
    row = line.lstrip().startswith('|')
    lead = LEAD.match(line, len(line) - len(line.lstrip(' \t|')) if row else 0)
    opener = re.compile(r'[\[(*_]*').match(line, lead.end()).end()  # `[PAY-1]`, `**PAY-1**`: an id may sit in these
    first = next((x for x in spans if x[0] in (lead.end(), opener)), None)  # the id the line starts with
    own = line[first[0] : first[1]] if first else ''
    at = first[1] if first else lead.end()
    while (
        own and at < len(line) and (line[at] in ' :.-\u2013' + '|' * row or opener > lead.end() and line[at] in ')]*_')
    ):
        if line[at] == ']' and line[at + 1 : at + 2] in ('(', '['):  # `[PAY-2](address)`: the link stays whole
            break
        at += 1
    end = len(line.rstrip().rstrip('|')) if row else len(line.rstrip())
    body = line[at:end]
    for a, b in reversed([x for x in spans if x[0] >= at and x[1] <= end]):
        body = body[: a - at] + '(in the old plan: %s)' % line[a:b] + body[b - at :]
    return '' if row else lead.group(1), own, body.strip()


def twice(text, pattern='', lines=None):
    """The sentence that refuses an old plan using an id for more than one line, naming each such id, or ''."""
    seen = {}
    for n, _, line, spans, kind in lines or read(text, pattern):
        if kind == 'text' and (own := pieces(line, spans)[1]):
            seen.setdefault(own, []).append(n)
    dup = [(own, at) for own, at in seen.items() if len(at) > 1]
    if not dup:
        return ''
    more = ''.join('; %s for lines %s' % (o, ' and '.join(map(str, a[:5]))) for o, a in dup[1:5])
    rest = len(dup) - 5
    return (
        'The old plan uses %s for two lines: lines %s; give each its own id or drop one%s%s, or run again with '
        '--renumber (the kit gives the second and later uses of an id a number of its own, such as %s-2, and shows '
        'each before your typed yes).'
    ) % (
        dup[0][0],
        ' and '.join(map(str, dup[0][1][:5])),
        (' (also ' + more[2:] + ')') * bool(more),
        (' and %d more ids' % rest) * (rest > 0),
        dup[0][0],
    )


def prepare(text, pattern='', lines=None, name='the old plan'):
    """A copy that is safe to give to `plan ids`: the kit's own marks escaped, hidden characters taken out; each line's
    text kept as a quotation on a line of its own ("from the old plan, quoted: ..."), the id it started with moved
    after it as "(was, in the old plan: X)", an id only mentioned in it marked "(in the old plan: X)"; a heading
    replaced by "Section N" with its words quoted on a rule line under it: a heading is no requirement and no anchor
    or marker holds an old word."""
    out, heads = [], 0
    for n, raw, line, spans, kind in lines or read(text, pattern):
        if kind in ('drop', 'prose', 'anchor', 'empty', 'closed'):
            continue  # a table's header, prose round a table of ids, an anchor, a row of only an id: no requirement
        if kind == 'keep':
            out += [] if BARE.match(raw) else [raw]  # an empty item is no requirement
        elif kind == 'heading':
            heads += 1
            m = HEADING.match(raw)
            # the anchor is "Section N" and no more; the words sit in a line the reader of units skips (a rule line)
            out += ['%s Section %d' % (m.group(1), heads), '--- ' + QUOTED % m.group(2), '']
        else:
            lead, own, body = pieces(line, spans)
            if not body:
                continue  # nothing is left of this line (a marker, a hidden character): no empty requirement
            mark = ' (was, in the old plan: %s)' % own if own else ''
            body, where = oldshape.cut(body, n, name)
            out += [(lead + QUOTED % body + where + mark).rstrip(), '']
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out).lstrip('\n')).rstrip('\n') + '\n'  # no blank lines in front


def kept_ids(root, name):
    """{old id: the kit's id} read from the product document's lines of this plan: each id a line started with."""
    prd = Path(root, 'docs/program/PRD.md').read_text(encoding='utf-8')
    got = {}
    for line in prd.splitlines():
        m = re.match(r'- (R-\d+): ', line)
        if m and '/%s >' % name in line:
            got.update({w: m.group(1) for w in re.findall(r'\(was, in the old plan: ([^)]*)\)', line)})
    return got


def refused(
    root,
    path,
    text,
    pattern='',
    limit=LIMIT,
    name='the old plan',
    out=print,
    quiet=False,
    sink=None,
    renumber=False,
    info=None,
):
    """(the sentence that refuses this document, or ''; the copy `plan ids` is given): the one check that `oldplan take`
    and `plan ids` both make. What was not taken whole is reported first: five lines and a count here, and the whole
    list handed to `sink` (written by `take` only when it stores)."""
    whys, prepared, parsed = reasons(path, text, pattern, limit, name, renumber)
    if info is not None and parsed is not None:
        info.setdefault('renamed', []).extend((path, *x) for x in parsed.renamed)
    if parsed is not None and not quiet:
        said, full = oldshape.report(oldshape.survey(parsed, pieces), name)
        sink is None or sink.extend('%s: %s' % (Path(path).name, x) for x in full)
        for line in said:
            out(line)
    return said_together(whys + [scan(root, text) if text else '']), prepared


MASTER = 'docs/program/PRD.md'
TEMPLATE = Path(__file__).resolve().parents[2] / 'templates' / 'plan' / 'prd.md'


def master_facts(root):
    """What the master file shows, as data for the core's verdict (`common.master_write`): the lines of each marker,
    whether the begin marker stands inside a fenced block, and whether what stands before it is not what the kit's
    template has there (the template itself is compared, not one title)."""
    from sfk.plan import REQ_BEGIN, REQ_END

    def head(t):
        return t.replace('\r\n', '\n').lstrip('\ufeff').split(REQ_BEGIN, 1)[0]

    p = Path(root, MASTER)
    text = p.read_text(errors='replace', encoding='utf-8') if p.is_file() else ''
    linked = filesafe.refusal(root, MASTER) if os.path.lexists(p) else ''  # the sentence, or ''
    lines = text.splitlines()
    b, e = ([n for n, x in enumerate(lines, 1) if x.strip() == m] for m in (REQ_BEGIN, REQ_END))
    fenced = bool(b) and sum(x.lstrip().startswith('```') for x in lines[: b[0]]) % 2 == 1
    return {
        'begin': b,
        'end': e,
        'fenced': fenced,
        'linked': linked,
        'own': head(text) != head(TEMPLATE.read_text(encoding='utf-8')),
    }


def refusal_words(facts):
    """The sentence for markers the kit's reader would not see, naming the lines."""
    b, e = facts['begin'], facts['end']
    if facts.get('linked'):
        return facts['linked']
    if bool(b) != bool(e):
        return 'Only the %s marker stands in %s (line %d): add the other one, or take it out, then run this again.' % (
            'begin' if b else 'end',
            MASTER,
            (b or e)[0],
        )
    if len(b) > 1 or len(e) > 1:
        return 'The markers stand more than once in %s (begin on line %s, end on line %s): keep one pair.' % (
            MASTER,
            ', '.join(map(str, b)),
            ', '.join(map(str, e)),
        )
    if b[0] > e[0]:
        return 'The end marker (line %d) stands before the begin marker (line %d) in %s: put them the other way.' % (
            e[0],
            b[0],
            MASTER,
        )
    return 'The begin marker (line %d) is inside a fenced code block, where it is not read: move it out.' % b[0]


@contextlib.contextmanager
def own_bytes(root):
    """What is written into the master file leaves every byte outside the two markers as it was (line ends, a byte-order
    mark, a missing last newline); the lines between them take the file's own line end."""
    from sfk.plan import REQ_BEGIN, REQ_END

    p = Path(root, MASTER)
    before = p.read_bytes() if p.is_file() else None
    yield
    if before is None or not p.is_file() or (after := p.read_bytes()) == before:
        return
    b, e = REQ_BEGIN.encode(), REQ_END.encode()

    def cut(data):  # (up to and with the line of the begin marker, between, from the line of the end marker)
        top = data.index(b'\n', data.index(b)) + 1
        low = data.rfind(b'\n', 0, data.index(e)) + 1
        return data[:top], data[top:low], data[low:]

    eol = b'\r\n' if cut(before)[0].endswith(b'\r\n') else b'\n'
    middle = cut(after)[1].replace(b'\r\n', b'\n').replace(b'\n', eol)
    filesafe.write(root, MASTER, cut(before)[0] + middle + cut(before)[2])


def ask_first(root, count, line, yes):
    """The sentence that stops a write into the master file, or '' when it may go on: the core decides (a refusal, or
    the owner's typed yes), this words it. Nothing is written into the project's own file before the owner says yes."""
    from sfk import common

    facts = master_facts(root)
    verdict = common.master_write(facts, count, yes)
    if verdict == 'refuse':
        return refusal_words(facts)
    return (
        (
            'docs/program/PRD.md is your own file, not one the kit made. This would write %d lines into it, between '
            'the markers `factory-requirements:begin` and `factory-requirements:end`, and change nothing outside them. '
            'Nothing is written until you say yes: at your own terminal, %s --yes'
        )
        % (count, line)
    ) * (verdict == 'ask')


READS = (
    'I read plain text and markdown files in this project folder, one or several in a run, each kept apart. I do not '
    'read a tracker, a spreadsheet, a Word or PDF file, or anything that is not in this folder: a plan that lives '
    'there is for you to put in a file here.'
)


def take(root, files, pattern='', limit=LIMIT, out=print, yes=False, renumber=False, heading=''):
    """Propose, never approve: each document, a read-only copy under `docs/history/old-plan/`, then its requirement ids
    in the product document as a plan change. A refusal stores nothing (nor does one file of several); nothing goes into
    the project's own master file before the owner says yes."""
    out(READS)
    srcs = [Path(f) for f in files]
    if not srcs or len({x.name for x in srcs}) != len(srcs):
        raise FactoryError('Give me the plan files, each with a name of its own. Nothing was stored.')
    made, listed, info = [], [], {}
    for src in srcs:
        if why := outside(root, src):
            raise FactoryError(why + ' Nothing was stored.')
        if not src.is_file():
            raise FactoryError('There is no file at %s. Nothing was stored.' % src)
        text = '' if src.suffix.lower() in NOT_TEXT else src.read_text(errors='replace', encoding='utf-8')
        if heading and text:  # only the rows under one heading are read; the copy keeps the whole file
            got = oldshape.under(text, heading)
            if got is None:
                raise FactoryError('There is no heading "%s" in %s. Nothing was stored.' % (heading, src.name))
            text = got[0]
            out(
                'Taking only what is under "%s" (lines %d to %d of %s); the rest is kept in the copy and not read.'
                % ((heading, *got[1], src.name))
            )
        why, prepared = refused(
            root, src, text, pattern, limit, '%s/%s' % (KEPT, src.name), out, sink=listed, renumber=renumber, info=info
        )
        if why:
            raise FactoryError('%s%s' % (why, '' if 'Nothing was stored' in why else ' Nothing was stored.'))
        made.append((src, text, prepared))
    line = 'factory oldplan take %s%s' % (' '.join(str(x) for x in srcs), ' --renumber' * renumber)
    if renamed := info.get('renamed'):
        out('The kit gives the second and later uses of an old id a number of its own:')
        for f, old, new, n in renamed[:10]:
            out('  %s, line %d: %s is kept as %s' % (Path(f).name, n, old, new))
        out('  (and %d more)' % (len(renamed) - 10) * (len(renamed) > 10))
        if not yes:
            raise FactoryError('Nothing is stored until you say yes to this, at your own terminal: %s --yes' % line)
        from sfk import common

        common.owner_asks('renumber these %d ids as shown' % len(renamed), 'yes')
    if why := ask_first(root, sum(len(parts_of(m[2])) for m in made), line, yes):
        raise FactoryError(why + ' Nothing was stored.')
    for src, _, _ in made:  # every file this writes is looked at before the first is written
        for rel in (
            '%s/%s' % (KEPT, src.name),
            '%s/%s' % (KEPT, 'ids.json' if len(made) == 1 else src.stem + '.old-ids.json'),
            'docs/plan/functional/%s' % src.name,
            'docs/plan/functional/%s.ids.json' % src.stem,
            'docs/program/PRD.md',
        ):
            if why := filesafe.refusal(root, rel):
                raise FactoryError(why + ' Nothing was stored.')
    with own_bytes(root):
        for src, text, prepared in made:
            keep(root, src, text, prepared, len(made) == 1, out)
    oldshape.keep_list(root, listed)
    if listed:
        out('The whole list, with the reason for each line, is in %s.' % oldshape.LIST_FILE)
    out('Proposed, not approved: nothing here is a requirement until you approve the plan on the page.')


def keep(root, src, text, prepared, alone, out):
    """Store one document: its read-only copy, its requirement ids and the list of its old ids (`ids.json` when it is
    the only one, else `<name>.old-ids.json`, so that each file's lines stay apart)."""
    from planning import requirement_ids

    home = Path(root, KEPT, src.name)
    had = home.exists()
    old = home.read_bytes() if had else None
    filesafe.write(root, '%s/%s' % (KEPT, src.name), src.read_bytes(), readonly_ok=True)  # never through a link
    home.chmod(0o444)  # a read-only copy: the evidence, never edited
    seen = []

    def say(line):  # a line for each requirement is too many on a screen: five, and a count
        if re.fullmatch(r'R-\d+ (new|changed|retired)', line):
            seen.append(line)
            return len(seen) <= FEW and out(line)
        return out(line)

    try:
        with tempfile.TemporaryDirectory() as t:
            textio.write_text(Path(t, src.name), prepared)
            requirement_ids.make_ids(root, str(Path(t, src.name)), say)
        len(seen) > FEW and out(
            '  (and %d more requirement lines like these; the ids are in the kept list)' % (len(seen) - FEW)
        )
    except FactoryError:
        home.chmod(0o644)  # a refusal leaves nothing stored
        filesafe.write(root, '%s/%s' % (KEPT, src.name), old, readonly_ok=True) if had else home.unlink()
        had and home.chmod(0o444)
        raise
    ids = Path(root, KEPT, 'ids.json' if alone else src.stem + '.old-ids.json')
    filesafe.write(root, str(ids.relative_to(root)), json.dumps(kept_ids(root, src.name), indent=1) + '\n')
    out(
        'Kept a read-only copy at %s and the old ids beside it at %s.' % (home.relative_to(root), ids.relative_to(root))
    )
    if dropped := strip(text)[1]:
        out("%d hidden characters were removed from the old plan's lines." % dropped)


def plain_text(file):
    """The text of a file, or None when it is not UTF-8 (`plan ids` then names that in its own words)."""
    try:
        return Path(file).read_text(encoding='utf-8')
    except UnicodeDecodeError:
        return None


def ids(root, cfg, file, yes=False, out=print):
    """`factory plan ids FILE`: the refusals of `oldplan take` first (the same check), then the owner's yes before a
    line goes into a master file that is the project's own, then the ids as before."""
    from planning import requirement_ids

    most = (cfg or {}).get('plan_requirements_max')
    if (
        file
        and Path(file).is_file()
        and Path(file).suffix.lower() not in NOT_TEXT
        and (text := plain_text(file)) is not None
    ):
        why, _ = refused(
            root, file, text, (cfg or {}).get('id_pattern') or '', limit_of(most), Path(file).name, out, True
        )
        if why:
            raise FactoryError(why + ' Nothing was written.')
        if why := ask_first(root, len(requirement_ids.parts(text)[0]), 'factory plan ids %s' % file, yes):
            raise FactoryError(why)
    with own_bytes(root):
        requirement_ids.make_ids(root, file, out, most=most)


def judge(root, data, own=''):
    """([problems], [{task, verdict, file, quote}], [{item, reason}]) of the chat's reading of the old task list. A
    status cell is never read; `exists` and `partly` need a file inside the project and a line that is in it."""
    bad, tasks, left = [], [], []
    for t in data.get('tasks', []):
        name, verdict = str(t.get('task', '')).strip(), t.get('verdict')
        where, quote = Path(root, str(t.get('file', ''))), str(t.get('quote', '')).strip()
        if not name or verdict not in VERDICTS:
            bad.append('%r: the verdict is one of exists, partly or nothing' % name)
        elif verdict != 'nothing':
            inside = where.is_file() and Path(root).resolve() in where.resolve().parents
            if (
                not inside
                or Path(KEPT) in Path(t['file']).parents
                or not quote
                or quote not in where.read_text(errors='replace', encoding='utf-8')
            ):
                bad.append('%s: "%s" is not a line of %s' % (name, quote, t.get('file')))
                continue
            if why := weak_quote(root, quote, str(t['file']), own):
                bad.append('%s: "%s" %s' % (name, quote, why))
                continue
        tasks.append({k: t.get(k, '') for k in ('task', 'verdict', 'file', 'quote')})
    for x in data.get('left_out', []):
        if str(x.get('reason', '')).strip() and str(x.get('item', '')).strip():
            left.append({'item': x['item'], 'reason': x['reason']})
        else:
            bad.append('%r is left out with no reason' % x.get('item'))
    return bad, tasks, left


FEWEST_WORDS = 3  # a quote of fewer words proves nothing: `return 1` is in half the files of a project


def weak_quote(root, quote, file, own=''):
    """The sentence that says why a quote cannot show a task is there, or '': it is too short, it is more than one
    line, or the same line is in other files of the project too (it then shows nothing about this one). `own` is the
    chat's file of verdicts, which holds every quote and is no witness."""
    if len(quote.split()) < FEWEST_WORDS or '\n' in quote:
        return 'is not enough to show a task is there: quote one line of at least %d words' % FEWEST_WORDS
    from sfk.common import run

    if file == own or Path(file).parts[:1] == ('.factory',):
        return "is in a file of the kit's own, which shows nothing: quote a file of the project"
    tracked = run(['git', 'ls-files', '--error-unmatch', '--', file], cwd=str(root)).returncode
    if tracked == 128 or tracked == 124:
        return 'could not be checked: git did not answer, so I cannot tell that %s is a file of the project' % file
    if tracked:
        return 'is in a file git does not track (%s): commit it, or quote a file of the project that it holds' % file
    changed = run(['git', 'diff', '--quiet', 'HEAD', '--', file], cwd=str(root)).returncode
    if changed == 1:  # what the chat wrote into a tracked file a minute ago proves nothing about the project
        return 'is in %s, which has changes that are not committed: quote the committed file, or commit it first' % file
    if changed:
        return 'could not be checked: git did not say whether %s has changes that are not committed' % file

    out = ':(exclude)'
    r = run(
        [
            'git',
            'grep',
            '-l',
            '-I',
            '-F',
            '--untracked',
            '-e',
            quote,
            '--',
            '.',
            out + KEPT,
            out + '.factory',
            *([out + own] if own else []),
        ],
        cwd=str(root),
        timeout=20,
    )
    if r.returncode not in (0, 1):  # 1 is "nowhere"; a search that did not finish says nothing
        return 'could not be checked: git %s, so I cannot tell that this line is only in this file' % (
            'did not answer in time' if r.returncode == 124 else 'could not search the project'
        )
    others = [x for x in r.stdout.splitlines() if x and x != file] if r.returncode == 0 else []
    if others:
        return 'is also in %d other file(s), such as %s: quote a line that only this file has' % (
            len(others),
            others[0],
        )
    return ''


def screen(tasks, left):
    """What the owner reads: the first work (what is not done) and what was left out, each with its reason."""
    todo = [t for t in tasks if t['verdict'] != 'exists']
    out = ['First work']
    for t in todo[:15]:
        out.append(
            '  - %s (%s)' % (t['task'], 'half there: ' + t['file'] if t['verdict'] == 'partly' else 'nothing yet')
        )
    out += ['  - (and %d more)' % (len(todo) - 15)] * (len(todo) > 15) + ['  - nothing is left to do'] * (not todo)
    out += ['Already there: %d task(s)' % (len(tasks) - len(todo)), 'Left out']
    out += ['  - %s: %s' % (x['item'], x['reason']) for x in left] or ['  - nothing']
    return out + ['This step runs no model.']


AROUND = 2  # lines shown before and after the quoted one


def lines_around(root, t):
    """([the file's lines], the index of the first line holding the quote, or None): the lines the owner is shown."""
    try:
        lines = Path(root, t['file']).read_text(errors='replace', encoding='utf-8').splitlines()
    except OSError:
        return [], None
    return lines, next((i for i, x in enumerate(lines) if t['quote'] in x), None)


def in_comment_block(lines, i):
    """True when line `i` is inside a block comment (/* ... */) or a triple-quoted string (a docstring) that opened on
    an earlier line: a quote there is prose about the code, not the code."""
    before = '\n'.join(lines[:i])
    if before.rfind('/*') > before.rfind('*/'):
        return True
    return any(before.count(q) % 2 for q in ('"""', "'''"))


def kind_of(t, root=None):
    """What kind of proof a quote is, when it is a weak one: ' (a comment)', ' (a test)', ' (a vendored copy)' or ''.
    With `root`, a line inside a block comment or a docstring is a comment too."""
    parts = {x.lower() for x in Path(t['file']).parts[:-1]}
    if parts & {'vendor', 'vendored', 'third_party', 'node_modules', 'site-packages'}:
        return ' (a vendored copy)'
    if parts & {'test', 'tests', 'spec', 'specs', '__tests__'} or Path(t['file']).name.startswith('test_'):
        return ' (a test)'
    if t['quote'].lstrip().startswith(('#', '//', '/*', '--')):
        return ' (a comment)'
    if root is not None:
        lines, i = lines_around(root, t)
        if i is not None and in_comment_block(lines, i):
            return ' (a comment)'
    return ''


def shown(line):
    """One line of a file as it is shown: no control characters, and cut at 100."""
    return ''.join(c if c.isprintable() else '?' for c in line.strip())[:100]


def there(tasks, root=None):
    """One line for each task said to be there: its file and the quoted line, the lines around it, and what a quote
    shows and does not."""
    got = [t for t in tasks if t['verdict'] == 'exists']
    if not got:
        return []
    out = []
    for t in got:
        out.append('  - %s: %s, "%s"%s' % (t['task'], t['file'], t['quote'], kind_of(t, root)))
        lines, i = lines_around(root, t) if root is not None else ([], None)
        if i is not None:
            near = range(max(0, i - AROUND), min(len(lines), i + AROUND + 1))
            out += ['      %s %4d  %s' % ('>' if n == i else '|', n + 1, shown(lines[n])) for n in near]
    return out + ['  A quote proves only that the line is in the file, not that the task is done.']


def evidence(root, path, out=print, ask=input):
    """Read the chat's file of verdicts, check each quoted line, show every task said to be there with its file and
    line, and ask the owner which of them are not done (they become first work); keep the verdicts beside the old plan
    and print the screen."""
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise FactoryError('I could not read the verdicts as JSON at %s. Nothing was stored.' % path) from None
    inside = os.path.relpath(os.path.abspath(path), os.path.abspath(root))
    bad, tasks, left = judge(root, data, '' if inside.startswith('..') else inside)
    if bad:
        raise FactoryError('Some verdicts have no line to show: %s. Nothing was stored.' % '; '.join(bad))
    if got := there(tasks, root):
        from sfk import common

        common.need_terminal()  # the owner answers: a chat's input is not the owner
        out('The chat says these tasks are already there:')
        [out(x) for x in got]
        typed = ask('Type the names of tasks not done, with commas. Pressing Enter says every task listed is done: ')
        said = [x.strip() for x in typed.split(',') if x.strip()]
        names = {t['task'].strip().lower(): t for t in tasks if t['verdict'] == 'exists'}
        if unknown := [x for x in said if x.lower() not in names]:
            raise FactoryError('%s is not one of those tasks. Nothing was stored.' % ', '.join(unknown))
        for x in said:  # the owner's word moves it back: it is first work, with no file or line to stand on
            names[x.lower()].update(verdict='nothing', file='', quote='')
    filesafe.write(root, KEPT + '/evidence.json', json.dumps({'tasks': tasks, 'left_out': left}, indent=1) + '\n')
    for line in screen(tasks, left):
        out(line)
