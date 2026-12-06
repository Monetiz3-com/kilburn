"""A review's Blocker lines: read from the text (never from a quote or a fenced block, 20 lines at most) and judged
against what the card serves, what the pull request changes and what its checks said. This decides nothing by itself:
the core sends the work back, holds it or asks again from the state it returns (`blocker`, `inherited`, `advisory`)."""

import re

LINE = re.compile(r'^\s*(?:[-*]\s+)?blocker:\s*(\S+)\s+(.+?)\s+actual:\s*(\S.*?)\s+expected:\s*(\S.*?)\s*$', re.I)
ID = re.compile(r'^(?:(R-\d+)|([A-Za-z0-9_.-]+)#([1-9]\d*))$')  # a requirement, or one acceptance line of a task
FILE = re.compile(r'^(\S+?):(\d+)(?::\d+|-\d+)?$')  # app.py:12, app.py:12:5 and app.py:12-20
LOOKS = re.compile(r'^\s*(?:[-*]\s+)?blocker:', re.I)  # a line that claims to be a blocker
MARKER = re.compile(r'^\s*(?:[-*]|\d+[.)])\s+')
READ, KEEP = 20, 40  # lines read for blockers; remarks kept


def read(body):
    """([(id, evidence, actual, expected, line)], remarks): the lines after the marker line. A line inside a quote or a
    fenced block (an unclosed fence covers the rest) is not read, and nor is a line claiming to be a blocker after the
    20th such line (prose and blank lines are not counted)."""
    found, rest, fenced, asked = [], [], False, 0
    for raw in (body or '').splitlines()[1:]:
        line = raw.strip()
        if line.startswith(('```', '~~~')):
            fenced = not fenced
        elif line and not fenced and not line.startswith('>'):
            asked += bool(LOOKS.match(line))  # prose and blank lines do not count toward the limit
            m = LINE.match(line) if asked <= READ else None
            if m:
                found.append((*m.groups(), line))
            else:
                rest.append(MARKER.sub('', line))
    return found, rest


def covers(path, wanted):
    return path == wanted or path.startswith(wanted.rstrip('/') + '/') or re.fullmatch(_glob(wanted), path) is not None


def _glob(g):
    return re.escape(g).replace(r'\*\*', '.*').replace(r'\*', '[^/]*')


def one(id_, evidence, seen):
    """'blocker', 'inherited', 'journey' or '' (no blocker) for one line. `seen`: served, consumed, changed (None:
    unknown), conclusions, paths, lines, anyid (a card with no requirement list has no ids to check)."""
    m = ID.match(id_)
    if not m or (m.group(1) and not (seen.get('anyid') or id_ in seen['served'])):
        return ''
    if m.group(2) and m.group(2) not in seen['consumed']:
        return ''
    if evidence.lower().startswith('journey:'):
        return 'journey'  # a public step of the card: shown to the owner, no round
    if evidence.lower().startswith('trace:'):
        got = (seen.get('conclusions') or {}).get(evidence[6:].strip())
        return 'blocker' if got and got != 'success' else ''  # a passing or missing check shows no fault
    f = FILE.match(evidence)
    if not f or int(f.group(2)) < 1:
        return ''
    name, line = f.group(1), int(f.group(2))
    if seen['changed'] is None or name in seen['changed']:
        return 'blocker'  # unknown files fail closed
    reach = (seen.get('lines') or {}).get(name)
    if (
        m.group(2)
        and reach
        and line <= reach
        and any(covers(name, p) for p in (seen.get('paths') or {}).get(m.group(2), []))
    ):
        return 'inherited'  # an unchanged file of a predecessor the card consumes
    return ''


def judge(body, seen):
    """{'state': 'blocker' | 'inherited' | 'advisory', 'inherited': [guarantee], 'journeys': n, 'remarks': [text]}."""
    found, remarks = read(body)
    got, held, journeys, cites, defects = [], [], 0, [], []
    for id_, evidence, actual, expected, line in found:
        kind = one(id_, evidence, seen)
        got.append(kind)
        if kind == 'inherited' and id_ not in held:
            held.append(id_)
        if kind == 'inherited':
            f = FILE.match(evidence)
            defects.append(dict(id=id_, file=f.group(1), line=int(f.group(2)), actual=actual, expected=expected))
        journeys += kind == 'journey'
        if kind == 'blocker' and FILE.match(evidence):
            cites.append((FILE.match(evidence).group(1), int(FILE.match(evidence).group(2))))
        if kind in ('', 'journey'):
            remarks.append(line)
    state = 'blocker' if 'blocker' in got else 'inherited' if held else 'advisory'
    return {
        'state': state,
        'inherited': held,
        'journeys': journeys,
        'cites': cites,
        'defects': defects,
        'remarks': remarks[:KEEP],
    }


def reach(gh, head, reviews, consumed, changed):
    """{file: its length in lines at `head`} for the unchanged files that change requests of this head cite for a
    predecessor the card consumes (five files at most): what an inherited defect's line is checked against."""
    out = {}
    for r in reviews:
        if r.get('state') == 'CHANGES_REQUESTED' and r.get('commit_id') == head and consumed:
            for id_, evidence, *_ in read(r.get('body'))[0]:
                m, f = ID.match(id_), FILE.match(evidence)
                if m and m.group(2) in consumed and f and (changed is None or f.group(1) not in changed):
                    text = gh.file_on(head, f.group(1))[0] if len(out) < 5 else None
                    if text is not None:
                        out[f.group(1)] = len(text.splitlines())
    return out


HUNK = re.compile(r'^@@ -\S+ \+(\d+)(?:,(\d+))? @@', re.M)


def outside(cites, patches):
    """How many cited (file, line) lie outside every hunk of that file's patch (a file with no patch shown is not
    counted: it cannot be told)."""
    n = 0
    for name, line in cites:
        if name in patches:
            spans = [(int(a), int(a) + int(b or 1) - 1) for a, b in HUNK.findall(patches[name])]
            n += not any(a <= line <= b for a, b in spans)
    return n


def context(f):
    """What `judge` is held against, from a card's facts: the ids it serves (None for a plan: its review keeps the old
    reading), the predecessors it consumes, the changed files (None: not known), the checks' conclusions and the
    predecessors' paths and the cited files' lengths."""
    reqs = f.get('reqs')
    return dict(
        anyid=reqs is None,
        consumed={k[8:] for k in reqs or {} if k.startswith('depends:')},
        conclusions=f.get('check_conclusions'),
        paths=f.get('consumed_paths'),
        lines=f.get('file_lines'),
        served=None
        if f.get('is_plan')
        else {k for k, v in (reqs or {}).items() if re.fullmatch(r'R-\d+', k) and v not in ('retired', 'gone')},
        changed=f['active_files'],
    )
