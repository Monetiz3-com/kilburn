"""A number in the documents is a claim like any other. An audit found six numbers changed in the documents (a
rollback window, the plan limits, the size ceiling...) and no test noticed. So every number in the prose of the
README, `docs/*.md` and `docs/program/*.md` (not the build's wave files, which are records) that states a default, a
limit, a count or a time is one of three things:

- held: read here from the code, or from the record it reports, and compared exactly, with no tolerance;
- named: on the short list below with the reason it cannot be held (a date, an outside project's figure, an example);
- gone: the sentence says it without the number.

A number written as a word (two, fifteen, twenty) counts too where it states a default or a limit: before "by
default", or after "at most", "up to", "at least", "after", "over", "under", "within" or "every". Elsewhere a word such
as "two model families" or "one task" is a fact of the design, not a setting. The Python version the documents promise
is held against `pyproject.toml`.

Not counted as numbers to hold: dates, versions, commit ids, references (step 3, fault 12, item 7, wave 15, T31),
list markers, the step column of a table, and anything inside a code span or a code block. A setting's default shown in
a code span is held by `test_documents` (the settings page) or by the rule below that reads the sentence around it.

Run this file directly to list every number that is neither held nor named."""

import json
import re
import sys
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt, cutover
from reporting import health, summary
from test_ceilings import ceilings
from test_flow_skills import MAX_LINES as SKILL_LINES

from sfk import adapters, approvals, pack
from sfk.common import DEFAULTS

ROOT = Path(__file__).resolve().parent.parent
LEDGER = (ROOT / 'docs' / 'program' / 'BUILD-LEDGER.md').read_text()
TEMPLATE = json.loads((ROOT / 'cloud' / 'machine.json').read_text())
PARSER = (ROOT / 'scripts' / 'commandline' / 'parser.py').read_text()  # the options and their numbers
REAL_RUN = (ROOT / 'docs' / 'REAL-RUN.md').read_text()
PYPROJECT = (ROOT / 'pyproject.toml').read_text()


def files():
    found = ['README.md'] + sorted('docs/' + p.name for p in (ROOT / 'docs').glob('*.md'))
    found += sorted(
        'docs/program/' + p.name for p in (ROOT / 'docs' / 'program').glob('*.md') if not p.name.startswith('BUILD-')
    )
    return found


# Whole files whose numbers are a record of their day, not claims about the code. A sentence in them that states a
# setting's default is still held by the rules below.
RECORDS = {
    'docs/program/RESEARCH-long-running-agents.md': 'research notes quoting outside sources, each with its date',
    'docs/program/DESIGN-W23-libraries-research-reading.md': 'a design for a later landing: estimates, nothing built',
    'docs/program/DESIGN-code-map.md': "the code map's design, with the estimates made before it was built",
    'docs/program/DESIGN-0.9.4-code-notes.md': 'a design for 0.9.4: estimates and cited papers, nothing built',
    'docs/program/DESIGN-W23-providers-scanners-compute.md': (
        'a design of a later landing, its sizes estimated before it is built'
    ),
    'docs/program/CHANGELOG-for-0.9.0.md': 'the change log of past versions as it will be published, a record',
    'docs/program/STRESS-TEST.md': 'the stress test of 25 Nov 2026, a record of that day',
    'docs/program/SIM-fresh-start-findings.md': (
        'the findings of the adoption simulations of 28 Nov 2026, a record of that day'
    ),
    'docs/program/SIM-chat-driven-findings.md': (
        'the findings of the chat-driven set-up simulations of 28 Nov 2026, a record of that day'
    ),
    'docs/program/COVERAGE-W22.md': 'the coverage of the fifth wave as counted on 28 Nov 2026, a record of that day',
    'docs/program/VERDICTS-W22.md': 'the reviewers verdicts on the fifth landing as given by 28 Nov 2026, a record',
    'docs/program/VOICE-0.9.2.md': 'page lines and counts scanned on 2 Dec 2026, a record of that day',
    'docs/DESIGN.md': 'the first design and its decisions, kept as a record of what was decided and removed',
    'docs/COMPARISON.md': "other projects' figures, as read on the date the page gives; no number of the kit's",
    'docs/LEARNINGS.md': 'the lessons harvested from the first project, as they were written there',
}

# Sections that are a record of one measured run: their numbers are what was measured, not claims about the code.
RECORD_SECTIONS = {
    ('docs/LARGE-PROJECTS.md', 'What was measured'): 'a private project (BUILD-W19 D), a public JVM one; 26 Nov 2026',
}

MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
MONTHS += '|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec'
REFERENCE = (
    r'(?:steps?|faults?|items?|waves?|landings?|rules?|sections?|parts?|phases?|articles?|row|line|version|'
    r'issue|card|pull request|Step|Fault|Item|Wave|Landing|Rule|Section|Part|Phase|Article|Python|python|git|'
    r'HTTP|exit code|exits?|Version|v|#)'
)
NOT_A_CLAIM = [
    r'^\s*(?:\d+\.|-)\s+',  # a list marker
    r'^\|\s*\d+[a-z]?\s*\|',  # the number column of a table
    r'\b\d{1,2}(?:\s*(?:to|-|and)\s*\d{1,2})?\s+(?:%s)(?:\s+\d{4})?\b' % MONTHS,  # 25 Nov 2026
    r'\b(?:%s)\s+\d{1,2}(?:,\s*\d{4})?\b' % MONTHS,  # Nov 25, 2026
    r'\b(?:19|20)\d\d(?:-\d\d-\d\d)?\b',  # a year or a date
    r'\b\d+\.\d+(?:\.\d+)*\b',  # a version
    r'\b[0-9a-f]{7,40}\b',  # a commit id
    r'\b%s[ -]?\d+[a-z]?(?:\s*(?:to|and|-|,|or)\s*\d+[a-z]?)*' % REFERENCE,  # step 3, faults 4 and 7, items 25 to 30
    r'\b[A-Z]{1,4}-?\d+[a-z]?\b',  # T31, RT-01, W18
    r'\b\d+[a-z]?\s*(?:to|-)\s*\d+[a-z]?\s*(?=\))',  # (steps 8 to 12) after the word was cut
]
WORDS = dict(
    (w, i)
    for i, w in enumerate(
        'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen '
        'seventeen eighteen nineteen twenty'.split()
    )
)
WORDS.update(thirty=30, forty=40, fifty=50, sixty=60, ninety=90, hundred=100)
WORD = r'(?:%s)' % '|'.join(sorted(WORDS, key=len, reverse=True))
NUM = r'(?:\d[\d,]*|%s)' % WORD
LIMIT = r'(?:%s)' % '|'.join(sorted((w for w in WORDS if w not in ('zero', 'one')), key=len, reverse=True))
LIMIT_WORD = re.compile(
    r'\b(?:at most|up to|at least|after|over|under|within|every)\s+(%s)\b|\b(%s)\s+by default' % (LIMIT, LIMIT), re.I
)  # "at least one" and "every one" are logic, not a setting
NUMBER = re.compile(r'(?<![\w.])\d{1,3}(?:,\d{3})+(?![\w,])|(?<![\w.,])\d+(?![\w]|,\d)')


def blank(match):
    return ' ' * len(match.group(0))


def prose_lines(text):
    """(line number, line) for every line outside code blocks and comments; headings are left out."""
    text = re.sub(r'```.*?```', lambda m: '\n'.join(' ' * len(x) for x in m.group(0).split('\n')), text, flags=re.S)
    text = re.sub(r'<!--.*?-->', lambda m: '\n'.join(' ' * len(x) for x in m.group(0).split('\n')), text, flags=re.S)
    for n, line in enumerate(text.split('\n'), 1):
        if line.strip() and not line.startswith('#') and not re.fullmatch(r'[|\- :]*', line):
            yield n, line


def candidates(line):
    """[(start, number)] for each number in the line that could be a claim; positions are the line's own."""
    work = re.sub(r'`[^`]*`', blank, line)
    work = re.sub(r'\]\([^)]*\)', blank, work)
    work = re.sub(r'https?://\S+', blank, work)
    for rule in NOT_A_CLAIM:
        work = re.sub(rule, blank, work)
    found = [(m.start(), m.group(0)) for m in NUMBER.finditer(work)]
    for m in LIMIT_WORD.finditer(work):
        g = 1 if m.group(1) else 2
        found.append((m.start(g), m.group(g)))
    return found


def candidates_across(line, after):
    """The line's candidates, read with the first words of the next line, so that a date wrapped at its day (27 at
    the end of one line, November 2026 at the start of the next) is a date; positions stay the line's own."""
    lead = re.match(r'\s*(?:%s)\b(?:\s+\d{4}\b)?' % MONTHS, after)
    if not lead:
        return candidates(line)
    return [(start, number) for start, number in candidates(line + ' ' + lead.group(0).strip()) if start < len(line)]


def value(text):
    word = WORDS.get(text.lower())
    return float(word if word is not None else text.replace(',', ''))


# ---- held: each rule yields (span, the number as written, what the code says)


def held_defaults(line):
    """A setting named in a code span with its default beside it: `rollback_minutes`, 30 by default; `x` (default 8)."""
    shapes = [
        r'`(\w+)`[^`.;]{0,12}?\b(%s)\s+by default' % NUM,
        r'`(\w+)`[^`.;]{0,40}?\(default (%s)\)' % NUM,
        r'`(\w+)`[^`.;]{0,40}?\((%s) by default\)' % NUM,
        r'`(\w+)`\)?\s*\((%s)\)' % NUM,
        r'\(`(\w+)`, (%s)\)' % NUM,
    ]
    for shape in shapes:
        for m in re.finditer(shape, line):
            key = m.group(1)
            if key in DEFAULTS and isinstance(DEFAULTS[key], (int, float)) and not isinstance(DEFAULTS[key], bool):
                yield m.span(2), m.group(2), DEFAULTS[key]


def held_ceiling(line):
    """A size ceiling a document states, held to the number CONTRIBUTING.md decides for the folder the line names
    (the core when it names none of the packages beside it)."""
    stated = ceilings((ROOT / 'CONTRIBUTING.md').read_text())
    for m in re.finditer(r'ceiling of (\d[\d,]*) lines', line):
        before = line[max(0, m.start() - 80) : m.start()]
        yield m.span(1), m.group(1), stated[next((n for n in stated if n in before), 'core')]


def setting(path):
    """The shipped default at a dotted path (`models.secondary`), or None."""
    node = DEFAULTS
    for part in path.split('.'):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def held_entries(line):
    m = re.match(r'\| `([\w.]+)` \| \((\d+) entries\)', line)
    if m and isinstance(setting(m.group(1)), (dict, list)):
        yield m.span(2), m.group(2), len(setting(m.group(1)))


def first(pattern, text, group=1, cast=int):
    m = re.search(pattern, text, re.S)
    return cast(m.group(group).replace(',', '')) if m else 'not found in the code'


def threshold():
    budget = TEMPLATE['Resources']['SpendAlert']['Properties']['NotificationsWithSubscribers']
    return min(n['Notification']['Threshold'] for n in budget)


SHAPES_CAUGHT = first(r'(\d+)\s+of\s+\d+\s+planted secret shapes', REAL_RUN)
SHAPES_PLANTED = first(r'\d+\s+of\s+(\d+)\s+planted secret shapes', REAL_RUN)

# (pattern with one group, what the code or its record says): a sentence of any file in scope
EXPLICIT = [
    (  # set-up asks a question at most this many times (the Asker's loop), then stops
        r'\b(%s) empty answers' % NUM,
        lambda: first(r'for _ in range\((\d+)\)', (ROOT / 'scripts/onboarding/wizard.py').read_text()),
    ),
    (r'Python (\d\.\d+) or newer', lambda: first(r'requires-python = ">=(\d+\.\d+)"', PYPROJECT, cast=float)),
    (r'at most (%s) plain lines' % NUM, lambda: summary.MAX_LINES),
    (r'largest first \(at most (%s) rows\)' % NUM, lambda: adopt.GROUPS),
    (r'at most (%s) files, nothing risky' % NUM, lambda: DEFAULTS['small_files_max']),
    (r'\b(%s) attempts\b' % NUM, lambda: DEFAULTS['max_failures']),
    (r'\b(%s) model tools\b' % NUM, lambda: len(set(adapters.BY_BINARY.values()))),
    (r'[Aa]fter (%s) rounds' % NUM, lambda: DEFAULTS['max_review_rounds']),
    (r'records? is at most (\d+) bytes', lambda: approvals.MAX_BYTES),
    (r'over (\d+) (?:changed )?lines', lambda: health.PR_MAX_LINES),
    (r'changes at most (\d+) lines', lambda: DEFAULTS['task_lines_max']),
    (r'own learning, at most (\d+) lines', lambda: DEFAULTS['lessons_max_lines']),
    (r'the file is at most (\d+) lines', lambda: DEFAULTS['lessons_max_lines']),
    (r'Each is at most (\d+) lines', lambda: SKILL_LINES),
    (r'`MaxRunMinutes`, (\d+) by default', lambda: TEMPLATE['Parameters']['MaxRunMinutes']['Default']),
    (r'(\d+) percent of (?:it\b|the monthly)', threshold),
    (r'over (\d+) KB', lambda: pack.FILE_BYTES // 1024),  # a pack's limits, held against its reader
    (r'at most (\d+) KB', lambda: pack.FILE_BYTES // 1024),
    (r'(?:more than|at most) (\d+) files', lambda: pack.PACK_FILES),
    (r'(?:more than|at most) (\d+) packs', lambda: pack.PACKS),
    (r'lists the (\d+) things only', lambda: len(re.findall(r'(?m)^\d+\. \*\*', REAL_RUN))),
    (r'the (\d+)-hour wait deadline', lambda: DEFAULTS['wait_deadline_minutes'] / 60),
    (r'(\d+) when none is given', lambda: first(r"'--history',[^)]*const=(\d+)", PARSER)),
    (
        r'at least (\d+) characters of it',
        lambda: first(r'len\(version\) >= (\d+)', (ROOT / 'scripts/sfk/approvals.py').read_text()),
    ),
    (r'(?<!missed )\b(\d+) of \d+ planted (?:secret )?shapes', lambda: SHAPES_CAUGHT),
    (r'\d+ of (\d+) planted (?:secret )?shapes', lambda: SHAPES_PLANTED),
    (r'missed (\d+) of \d+ planted', lambda: SHAPES_PLANTED - SHAPES_CAUGHT),
]


def held_explicit(line):
    for pattern, code in EXPLICIT:
        for m in re.finditer(pattern, line):
            yield m.span(1), m.group(1), code()


def held_by_the_ledger(line):
    """The landing's test count and the go-ahead rounds' cases and findings are what the ledger records."""
    shapes = [r'held (\d[\d,]*) passing tests', r'tried (\d[\d,]*) cases', r'confirmed (\d[\d,]*)']
    for shape in shapes:
        for m in re.finditer(shape, line):
            recorded = re.search(r'(?<![\d,])%s(?![\d,])' % re.escape(m.group(1)), LEDGER)
            yield m.span(1), m.group(1), value(m.group(1)) if recorded else 'not in BUILD-LEDGER.md'


HELD = [held_defaults, held_ceiling, held_entries, held_by_the_ledger, held_explicit]

# ---- named: (file, a pattern on the line, the reason the number cannot be held)

STEPS = 'flow step numbers, not counts'
FLOW_TABLE = 'written by factory flow-table from the tests that pass, and checked by test_flow_table'
MEASURED = (
    'the seconds one walk of the adoption measured at 20,000 files (tests/test_the_whole_adoption_large.py prints them '
    'each run and bounds each one): a measurement of one machine, not a setting'
)
NAMED = [
    (
        'docs/REAL-RUN.md',
        r'(\d+)$',
        'the start of "14 of 16 planted secret shapes", which the audit measured: the record',
    ),
    ('docs/REAL-RUN.md', r'^\s*of (\d+) planted secret shapes', 'the number of shapes the audit planted: the record'),
    ('docs/REAL-RUN.md', r'not 0\)', 'an exit code'),
    (
        'docs/REAL-RUN.md',
        r'"the full set: \d+ tests in \d+ seconds, FAILED; leak pass: \d+ LEAKS"',
        "the owner's Mac run of 27 November, quoted as it printed: the record",
    ),
    ('docs/REAL-RUN.md', r'^\s*- (16) tests in (11) files failed', "the owner's Mac run of 27 November: the record"),
    ('docs/REAL-RUN.md', r'reported (60) rows, all with one cause', "the owner's Mac run of 27 November: the record"),
    ('docs/REAL-RUN.md', r'a 404 for', 'an HTTP status'),
    ('docs/REAL-RUN.md', r'with mode 750', "a folder's file mode"),
    ('docs/REAL-RUN.md', r'holds 0 checks', 'the output to expect on a fresh machine'),
    (
        'docs/CODEX.md',
        r'\b124\b',
        'the exit code of a command that timed out, as timeout(1) uses it; held by test_adapters',
    ),
    ('docs/COMMANDS.md', r'steps \(0, 1a to 13, 12b and C\)', STEPS),
    ('docs/COMMANDS.md', r'^\| `[\w-]+` \| [\d,a-z ]+(?:\([^)]*\))? \|', STEPS),
    ('docs/COMMANDS.md', r'#7 \(1230 characters|on #7 \(', 'an example of the line it prints'),
    ('docs/FORMATS.md', r'cut at 140 characters', "GitHub's own limit on a status description"),
    ('docs/RUNNER.md', r'140-character cut', "GitHub's own limit on a status description"),
    ('docs/HOW-IT-WORKS.md', r'back to the spec \(2\)|steps 8, 9, 10|and 11 send it back to the build \(7\)', STEPS),
    ('docs/FLOW.md', r'(?:Built|Partly): \d+ tests?', FLOW_TABLE),
    ('docs/program/PRD.md', r'(?:Built|Partly): \d+ tests?', FLOW_TABLE),
    ('docs/program/PRD.md', r'Steps 1 to 13', STEPS),
    ('docs/program/PRD.md', r'\(3 and 4 to 2; 8, 9, 10 and 11 to 7\)', STEPS),
    ('docs/program/PRD.md', r'to the owner \(4\)|\(11\)|\(13\)', STEPS),
    ('docs/PUBLISHING.md', r'"1 Commit" \(or "1 commit"', "the words GitHub's page shows"),
    ('docs/SETTINGS.md', r'never 0', 'user id 0 is the root user'),
    ('docs/SKILLS.md', r'^\| \[`[\w-]+`\]\(#[\w-]+\) \| \d+[a-z]? \|', STEPS),
    ('docs/SKILLS.md', r'\*\*Step:\*\* \d+', STEPS),
    ('docs/SKILLS.md', r'in Do \d+', 'a reference to a numbered line of the skill'),
]


def held_spans(line):
    return [(span, written, code) for rule in HELD for span, written, code in rule(line)]


def recorded_lines(path, text):
    """The line numbers that sit under a heading RECORD_SECTIONS names for this file."""
    out, inside = set(), False
    for n, line in enumerate(text.split('\n'), 1):
        if line.startswith('## '):
            inside = (path, line[3:].strip()) in RECORD_SECTIONS
        elif inside:
            out.add(n)
    return out


def uncovered(path):
    text = (ROOT / path).read_text()
    named = [(re.compile(p), why) for f, p, why in NAMED if f == path]
    skip = recorded_lines(path, text)
    out = []
    lines = list(prose_lines(text))
    for i, (n, line) in enumerate(lines):
        if n in skip:
            continue
        spans = [span for span, _, _ in held_spans(line)]
        spans += [m.span() for p, _ in named for m in p.finditer(line)]
        for start, number in candidates_across(line, lines[i + 1][1] if i + 1 < len(lines) else ''):
            if not any(a <= start < b for a, b in spans):
                out.append('%s:%d: %s   in: %s' % (path, n, number, line.strip()[:110]))
    return out


class NumbersInTheDocuments(unittest.TestCase):
    def test_a_date_wrapped_at_its_day_is_a_date_and_a_number_beside_it_is_still_read(self):
        self.assertEqual(candidates_across("By the owner's decision of 27", 'November 2026, a round is clean.'), [])
        found = candidates_across('a round of 572 cases on 27', 'November 2026')
        self.assertEqual([n for _, n in found], ['572'])
        self.assertEqual([n for _, n in candidates_across('the limit is 27', 'cases a day')], ['27'])

    def test_every_number_is_held_or_named(self):
        bad = [x for path in files() if path not in RECORDS for x in uncovered(path)]
        self.assertEqual(bad, [], 'hold it in this test, rewrite the sentence, or name it with a reason')

    def test_every_held_number_is_what_the_code_says(self):
        bad = []
        for path in files():
            for n, line in prose_lines((ROOT / path).read_text()):
                for _, written, code in held_spans(line):
                    if not isinstance(code, (int, float)) or value(written) != code:
                        bad.append('%s:%d says %s, the code says %s' % (path, n, written, code))
        self.assertEqual(bad, [])

    def test_every_named_number_is_still_there_and_has_a_reason(self):
        for path, pattern, why in NAMED:
            self.assertTrue(why.strip(), pattern)
            self.assertRegex(
                (ROOT / path).read_text(), re.compile(pattern, re.M), '%s no longer says it: drop it from NAMED' % path
            )

    def test_the_cut_over_list_has_as_many_steps_as_the_cut_over_checks(self):
        text = (ROOT / 'docs' / 'HOW-IT-WORKS.md').read_text().split('walks a checked list')[1].split('\n\n')[0]
        self.assertEqual(len(re.findall(r'(?m)^\s+\d+\. ', text)), len(cutover.STEPS))

    def test_the_records_are_named_files_with_a_reason(self):
        for path, why in RECORDS.items():
            self.assertTrue((ROOT / path).is_file(), path)
            self.assertTrue(why.strip(), path)
        for (path, heading), why in RECORD_SECTIONS.items():
            self.assertIn('\n## %s\n' % heading, (ROOT / path).read_text(), path)
            self.assertTrue(why.strip(), path)


if __name__ == '__main__':
    if sys.argv[1:] == ['list']:
        for path in files():
            if path not in RECORDS:
                print('\n'.join(uncovered(path)))
    else:
        unittest.main()
