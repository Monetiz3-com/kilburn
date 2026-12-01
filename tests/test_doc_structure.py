"""Every published page follows the one standard in `docs/README.md` ("How these pages are written").

Each published Markdown file is one of five kinds (front, guide, reference, explanation, record) or is kept as given;
a new file in none of them fails. A page of a kind carries that kind's headings in order, uses one word for each
thing (the words the standard refuses are found in its own voice, outside code, links and quotes), and its relative
links resolve. A page not yet brought into line is listed in `NOT_YET`: the list may only shrink, because a page that
already meets its kind's standard and is still listed fails too. The list is empty before a freeze."""

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FRONT = ['README.md']
GUIDES = [
    'CONTRIBUTING.md',
    'INSTALL-FOR-CHATS.md',
    'docs/DEMO.md',
    'docs/EXISTING-PROJECTS.md',
    'docs/FIRST-DAY.md',
    'docs/FIRST_HOUR.md',
    'docs/INSTALL.md',
    'docs/MACHINE.md',
    'docs/PRACTICE.md',
    'docs/PUBLISHING.md',
    'docs/QUICKSTART.md',
]
REFERENCE = [
    'docs/CODEX.md',
    'docs/COMMANDS.md',
    'docs/FAQ.md',
    'docs/FAULTS.md',
    'docs/FORMATS.md',
    'docs/INFRA.md',
    'docs/KNOWN-ISSUES.md',
    'docs/MODULES.md',
    'docs/PACKS.md',
    'docs/README.md',
    'docs/REAL-RUN.md',
    'docs/RUNNER.md',
    'docs/SETTINGS.md',
    'docs/SKILLS.md',
    'docs/TWO-ACCOUNTS.md',
    'docs/learnings/README.md',
    'docs/plan/README.md',
]
EXPLANATION = [
    'THREAT_MODEL.md',
    'docs/ARCHITECTURE.md',
    'docs/COMPARISON.md',
    'docs/FLOW.md',
    'docs/HOW-IT-WORKS.md',
    'docs/LARGE-PROJECTS.md',
    'docs/POSITIONING.md',
    'docs/WHY_IT_WORKS.md',
]
RECORDS = re.compile(r'^(?:docs/DESIGN\.md|docs/ROADMAP\.md|docs/program/[^/]+\.md|docs/history/.+\.md)$')
# kept as given, outside the kinds: adopted texts, the content of the starter files, skills and packs the kit copies,
# and the two files only a release writes (`factory fragments render`; the change-note gate refuses any other edit)
KEPT = re.compile(
    r'^(?:CODE_OF_CONDUCT\.md|SECURITY\.md|CHANGELOG\.md|docs/LEARNINGS\.md|\.github/.+|examples/.+|templates/.+|skills/.+|packs/.+|teampack/.+|profiles/.+'
    r'|scripts/.+|cloud/.+|tests/.+'
    r'|changes/.+|docs/learnings/(?!README\.md).+|docs/history/plan-v0\.3/FK-.+)$'
)  # change notes (the gate refuses an edit to a landed one) and fragment rows (a parser reads each as data)

# pages still to be brought into line by their writers; the list only shrinks, and is empty before a freeze
NOT_YET = []
# records whose opening line is still to be written, by name; the list only shrinks, and is empty before a freeze
RECORDS_NOT_YET = []

# the lists as the standard landed: a name may leave them, never join them
NOT_YET_AT_START = frozenset(
    [
        'CONTRIBUTING.md',
        'docs/CODEX.md',
        'docs/COMMANDS.md',
        'docs/EXISTING-PROJECTS.md',
        'docs/FAULTS.md',
        'docs/FIRST_HOUR.md',
        'docs/LARGE-PROJECTS.md',
        'docs/MACHINE.md',
        'docs/MODULES.md',
        'docs/PUBLISHING.md',
        'docs/REAL-RUN.md',
        'docs/RUNNER.md',
        'docs/SETTINGS.md',
        'docs/SKILLS.md',
        'docs/learnings/README.md',
    ]
)
RECORDS_AT_START = frozenset(
    [
        'docs/history/CYCLE-v0.2.md',
        'docs/history/LEARNINGS-v0.2.md',
        'docs/history/PHASE0-v0.2.md',
        'docs/history/README-v0.3.md',
        'docs/history/README.md',
        'docs/history/REGISTER-v0.2.md',
        'docs/history/plan-v0.3/README.md',
        'docs/program/BUILD-W10.md',
        'docs/program/BUILD-W11.md',
        'docs/program/BUILD-W12.md',
        'docs/program/BUILD-W13.md',
        'docs/program/BUILD-W14.md',
        'docs/program/BUILD-W15.md',
        'docs/program/BUILD-W16.md',
        'docs/program/BUILD-W17.md',
        'docs/program/BUILD-W18.md',
        'docs/program/BUILD-W19.md',
        'docs/program/BUILD-W2.md',
        'docs/program/BUILD-W20.md',
        'docs/program/BUILD-W21.md',
        'docs/program/BUILD-W22.md',
        'docs/program/BUILD-W23.md',
        'docs/program/BUILD-W3.md',
        'docs/program/BUILD-W4.md',
        'docs/program/BUILD-W5.md',
        'docs/program/BUILD-W6.md',
        'docs/program/BUILD-W7.md',
        'docs/program/BUILD-W8.md',
        'docs/program/BUILD-W9.md',
        'docs/program/CHANGELOG-for-0.9.0.md',
        'docs/program/COVERAGE-W22.md',
        'docs/program/DESIGN-W23-libraries-research-reading.md',
        'docs/program/DESIGN-W23-providers-scanners-compute.md',
        'docs/program/DESIGN-code-map.md',
        'docs/program/PRD.md',
        'docs/program/RESEARCH-long-running-agents.md',
        'docs/program/STRESS-TEST.md',
        'docs/program/VERDICTS-W22.md',
    ]
)

FRONT_HEADINGS = [
    'What Kilburn does',
    'The pipeline',
    'What you get, by situation',
    'Quick start',
    'How it works',
    'The faults it is built to prevent',
    'Existing codebases',
    'What you need',
    'Project status',
    'Security and where your code goes',
    'Documentation',
    'How it compares',
    'Roadmap: planned, not built',
    'Contributing, security and licence',
    'What only a real run can show',
]
GUIDE_HEADINGS = ['Before you start', '1. ', 'If something goes wrong', 'Next']
EXPLANATION_HEADINGS = ['Limits', 'See also']

# the words the standard refuses, each with the word it uses instead
REFUSED = [
    (r'\bsoftware factory kit\b', 'Kilburn'),
    (r'\btickets?\b', 'task or card'),
    (r'\bsprints?\b', 'wave'),
    (r'\bdashboard\b', 'the status page'),
    (r'\bconfig(?:uration)?\b', 'settings'),
    (r'\bPRs?\b', 'pull request'),
    (r'\bthe users?\b(?!-)', 'owner'),
    (r'\boperators?\b', 'owner'),
    (r'\blanders?\b', 'the account that lands work'),
    (r'\baudit rounds?\b', 'go-ahead round'),
    (r'\bsetup\b', 'set-up, or the command `factory setup`'),
    (r'\bcutover\b', 'cut-over, or the command `factory cutover`'),
    (
        r'\balways[\s\u00a0\u2010-\u2015-]+on\b[\s\u00a0\u2010-\u2015-]*(?:checks[\s\u00a0\u2010-\u2015-]+)?machines?\b',
        'checks machine',
    ),
    # the words below are common nouns, so each is refused only in the phrase the standard means
    (r'\bbatch(?:es)? of (?:tasks?|cards?)\b', 'wave'),
    (r'\b(?:the|a) human (?:decides|approves|reviews|merges|answers)\b', 'the owner, or a person'),
    (r'\bthe board\b', 'the status page'),
    (r'\b(?:a|the) servers? (?:that |which )?(?:tests|lands|grades|merges)\b', 'checks machine'),
    (r'(?-i:\bin CI\b|\bCI (?:machine|server)s?\b)', 'checks machine'),
    (r'\bthe author (?:writes|builds|reviews|opens)\b', 'builder'),
    (r'\b(?:the|a) deploy (?:happens|goes|finishes|starts)\b', 'release'),
    (r'\bflow stages?\b|\bstages? of the flow\b', 'step'),
]
SEEN_HERE = [  # the uses of a refused word that are another thing's name, each with why
    (r'\bbuild\s+ticket\s+ids?\b', "the build's own ids, in the words test_published_words pins"),
    (
        r"test runner's own configuration",
        "a test runner's own file (pytest.ini, jest.config.js), not Kilburn's settings",
    ),
]


DATE = r'(?:(?:\d{1,2} (?:to|and) )?\d{1,2} [A-Z][a-z]+ \d{4}|[A-Z][a-z]+ \d{4}|\d{4}-\d\d-\d\d)'


def published():
    """The pages `git ls-files` lists: in a copy with no git folder it lists none, so this test checks nothing there."""
    out = subprocess.run(['git', 'ls-files', '*.md'], cwd=str(ROOT), capture_output=True, text=True).stdout
    return sorted(x for x in out.split() if not x.startswith('.factory/'))


def kind(rel):
    for name, files in (('front', FRONT), ('guide', GUIDES), ('reference', REFERENCE), ('explanation', EXPLANATION)):
        if rel in files:
            return name
    if KEPT.match(rel):
        return 'kept'
    if RECORDS.match(rel):
        return 'record'
    return None


def own_voice(text):
    """The text with code, link targets, quoted words and quoted lines taken out: what the page says itself."""
    text = re.sub(r'```.*?```', ' ', text, flags=re.S)
    text = re.sub(r'`[^`\n]*`', ' ', text)
    text = re.sub(r'\]\([^)]*\)', ']', text)
    text = re.sub(r'https?://\S+|\b[\w-]+(?:\.[\w-]+)+/\S*', ' ', text)  # an address, with its scheme or bare
    text = re.sub(r'"[^"\n]*(?:\n[^"\n]*)?"|“[^”\n]*(?:\n[^”\n]*)?”', ' ', text)  # a quote, across one line break
    for pattern, _ in SEEN_HERE:
        text = re.sub(pattern, ' ', text)
    return text


def refused(text):
    said = re.sub(
        r'[\s\u00a0]+', ' ', own_voice(text)
    )  # any run of white space, a line break or a non-breaking space is one space
    return ['%r (say: %s)' % (m.group(0), use) for p, use in REFUSED for m in re.finditer(p, said, re.I)]


def headings(text):
    text = re.sub(r'```.*?```', ' ', text, flags=re.S)
    return re.findall(r'(?m)^## (.+)$', text)


def in_order(found, wanted):
    """Whether each wanted heading starts one found heading, in the wanted order."""
    i = 0
    for want in wanted:
        while i < len(found) and not found[i].startswith(want):
            i += 1
        if i == len(found):
            return False
        i += 1
    return True


def opening(text):
    """The paragraph after the title and the header line (and the sentence that says what `factory` is short for,
    which may come first): what the page is for."""
    parts = [x for x in text.split('\n\n') if not x.startswith('In this page `factory COMMAND` is short for')]
    return parts[2] if len(parts) > 2 and parts[1].startswith('> **') else (parts[1] if len(parts) > 1 else '')


def problems(rel, text):
    """What keeps one page from its kind's standard: empty when it meets it."""
    k, found, out = kind(rel), headings(text), []
    if k == 'record':
        line = opening(text)
        if not re.match(r'This is (?:a record of|a plan, as of) %s\b' % DATE, line):
            out.append('no dated line "This is a record of <date>: ..." or "This is a plan, as of <date>, ..."')
        return out
    if k not in ('front', 'guide', 'reference', 'explanation'):
        return out
    if not opening(text).strip() or opening(text).lstrip().startswith(('#', '|', '-', '>')):
        out.append('no sentence under the header line saying what the page is for')
    if k == 'front' and found != FRONT_HEADINGS:
        out.append("the sections are not the front page's, in order")
    if k == 'guide' and not in_order(found, GUIDE_HEADINGS):
        out.append('a guide needs: %s, in that order' % ', '.join(GUIDE_HEADINGS))
    if k == 'explanation':
        n = len(re.findall(r'[.!?](?:\s|$)', ' '.join(opening(text).split())))
        if not 3 <= n <= 5:
            out.append('an explanation opens with a summary of three to five sentences (%d)' % n)
        if found[-2:] != EXPLANATION_HEADINGS:
            out.append('an explanation ends with: %s' % ', '.join(EXPLANATION_HEADINGS))
    out += ['refused word %s' % x for x in refused(text)]
    for target in re.findall(r'\]\(([^)#\s]+)(?:#[^)]*)?\)', re.sub(r'```.*?```', ' ', text, flags=re.S)):
        if not target.startswith(('http', 'mailto')) and not (ROOT / rel).parent.joinpath(target).exists():
            out.append('link to %s does not resolve' % target)
    return out


def waiting(rel):
    return rel in NOT_YET or rel in RECORDS_NOT_YET


def grown(names, at_start):
    """The names a waiting list holds that it did not hold when the standard landed."""
    return sorted(set(names) - set(at_start))


class EveryPageHasAKind(unittest.TestCase):
    def test_every_published_file_is_of_one_kind_or_kept_as_given(self):
        self.assertEqual([rel for rel in published() if kind(rel) is None], [])

    def test_the_lists_name_files_that_exist(self):
        for rel in FRONT + GUIDES + REFERENCE + EXPLANATION + NOT_YET:
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_the_waiting_lists_only_shrink(self):
        self.assertEqual(grown(NOT_YET, NOT_YET_AT_START), [])
        self.assertEqual(grown(RECORDS_NOT_YET, RECORDS_AT_START), [])
        self.assertEqual(grown(NOT_YET + ['docs/NEW-PAGE.md'], NOT_YET_AT_START), ['docs/NEW-PAGE.md'])

    def test_a_new_record_without_its_line_is_checked_and_fails(self):
        rel = 'docs/program/BUILD-W99.md'
        self.assertEqual(kind(rel), 'record')
        self.assertFalse(waiting(rel))
        self.assertTrue(problems(rel, '# W99\n\nThe plan.\n'))
        self.assertTrue(problems(rel, '# W99\n\n> **Kilburn**: x.\n\nThe plan.\n'))
        self.assertEqual(problems(rel, '# W99\n\n> **Kilburn**: x.\n\nThis is a record of 1 May 2026: x.\n'), [])

    def test_a_new_page_in_no_list_is_refused(self):
        self.assertIsNone(kind('docs/NEW-PAGE.md'))
        self.assertEqual(kind('docs/program/BUILD-W99.md'), 'record')


class EachPageMeetsItsKind(unittest.TestCase):
    def test_every_page_brought_into_line_meets_its_kind(self):
        bad = {}
        for rel in published():
            if not waiting(rel):
                found = problems(rel, (ROOT / rel).read_text())
                if found:
                    bad[rel] = found
        self.assertEqual(bad, {})

    def test_a_page_already_in_line_leaves_the_waiting_list(self):
        done = [rel for rel in NOT_YET if not problems(rel, (ROOT / rel).read_text())]
        self.assertEqual(done, [], 'take these out of NOT_YET: they meet their kind')


class TheChecksFailWhenThePageIsWrong(unittest.TestCase):
    """Removal proofs: each check fails on a page with a heading taken out or a refused word planted."""

    TOP = '# A guide\n\n> **Kilburn**: x.\n\nThis page gets you a thing; an engineer reads it.\n\n'
    GUIDE = (
        TOP + '## Before you start\n\nA.\n\n## 1. Do it\n\nB.\n\n## If something goes wrong\n\nC.\n\n## Next\n\nD.\n'
    )

    def test_a_good_guide_passes_and_a_missing_heading_fails(self):
        self.assertEqual(problems('docs/QUICKSTART.md', self.GUIDE), [])
        for heading in GUIDE_HEADINGS:
            cut = re.sub(r'## %s[^\n]*\n\n[A-Z]\.\n\n?' % re.escape(heading), '', self.GUIDE)
            self.assertTrue(problems('docs/QUICKSTART.md', cut), heading)

    def test_a_planted_synonym_fails(self):
        for word in (
            'the software factory kit',
            'dashboard',
            'a PR',
            'the user',
            'setup',
            'cutover',
            'ticket',
            'a batch of tasks',
            'the human decides',
            'the board',
            'a server tests changes',
            'in CI',
            'the author writes',
            'a deploy happens',
            'the flow stages',
            'an always-on checks machine',
            'an always on machine',
            'an always\u2011on machine',
            'the  human\ndecides',
            'a human\u00a0decides',
            'a batch  of\ntasks',
            'an always  on machines',
            'an always\non machine',
        ):
            planted = self.GUIDE.replace('B.', 'Open %s.' % word)
            self.assertTrue(problems('docs/QUICKSTART.md', planted), word)
        self.assertEqual(problems('docs/QUICKSTART.md', self.GUIDE.replace('B.', 'Run `factory setup`.')), [])

    def test_an_explanation_needs_its_summary_limits_and_see_also(self):
        good = self.TOP.replace('This page gets you a thing; an engineer reads it.', 'One. Two. Three.')
        good += '## Body\n\nX.\n\n## Limits\n\nY.\n\n## See also\n\nZ.\n'
        self.assertEqual(problems('docs/FLOW.md', good), [])
        self.assertTrue(problems('docs/FLOW.md', good.replace('## Limits\n\nY.\n\n', '')))
        self.assertTrue(problems('docs/FLOW.md', good.replace('One. Two. Three.', 'One.')))

    def test_a_record_needs_its_dated_line(self):
        self.assertEqual(problems('docs/program/X.md', '# X\n\nThis is a record of 22 November 2026: the plan.\n'), [])
        self.assertTrue(problems('docs/program/X.md', '# X\n\nThe plan.\n'))
        ledger = '# L\n\nThis is a record of 22 to 28 November 2026: the build.\n'
        self.assertEqual(problems('docs/program/L.md', ledger), [])
        plan = '# P\n\nThis is a plan, as of 28 November 2026, for the sixth landing; status: planned.\n'
        self.assertEqual(problems('docs/program/P.md', plan), [])

    def test_the_old_name_of_the_checks_machine_fails_in_a_page_and_is_kept_in_a_quote(self):
        planted = self.GUIDE.replace('B.', 'The always-on machine tests it.')
        self.assertTrue(problems('docs/QUICKSTART.md', planted))
        self.assertEqual(problems('docs/QUICKSTART.md', self.GUIDE.replace('B.', 'Not "always-on machine".')), [])

    def test_a_broken_link_fails(self):
        self.assertTrue(problems('docs/QUICKSTART.md', self.GUIDE.replace('B.', 'See [it](NOPE.md).')))

    def test_addresses_quotes_and_names_with_a_hyphen_are_not_refused(self):
        for said in (
            'See code.claude.com/docs/en/setup.',
            'It prints "setup: input\nended".',
            'the user-level folder',
            'each build ticket\n   id',
        ):
            self.assertEqual(problems('docs/QUICKSTART.md', self.GUIDE.replace('B.', said)), [], said)

    def test_the_front_page_needs_its_sections_in_order(self):
        text = (ROOT / 'README.md').read_text()
        self.assertEqual(problems('README.md', text), [])
        self.assertTrue(problems('README.md', text.replace('\n## Existing codebases\n', '\n## Old codebases\n')))


if __name__ == '__main__':
    unittest.main()
