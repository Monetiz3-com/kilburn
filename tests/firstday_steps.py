"""What the walks of the first day share: the page they quote, the answers a chat writes, what the owner types, and
the base of a walk's tests (see `test_the_whole_first_day.py` for what the walk is and what it does not drive)."""

import functools
import io
import os
import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / 'docs' / 'FIRST-DAY.md').read_text()
ONE = {'new_repo': 'yes'}
# what a chat writes into the answers file for set-up (the owner's own words are typed, never written here)
ANSWERS = {
    'repo': 'acme/widgets',
    'project': 'existing',
    'builder': 'bot-build',
    'reviewer': 'bot-review',
    'merger': 'bot-merge',
    'runner': 'the-owner',
    'owners': 'the-owner',
    'tool': 'claude',
    'builder_model': 'claude',  # one tool does every job: the second tool's guard is not yet shown on a real run,
    'reviewer_model': 'claude',  # and a project can reach a cloud (the owner types the yes to one family below)
}
# what the owner types at set-up, each with the words of the question it answers; a prompt this list does not know
# fails the step (nothing is answered with a bare Enter), so a new question shows as one
SAME = (r'the repository you mean', 'y')
ONE_FAMILY = (r'Allow one model family for both', 'y')
TWO = (r'two GitHub accounts', 'n')
PRACTICE = (r'practice or real', 'practice')
REAL = [
    (r'practice or real', 'real'),
    (r'I understand this has not run for real', 'yes'),
    (r'To accept, type: this computer', 'this computer'),
]
LIVE = (r'does anything build or go live', 'no')  # the answer typed: Enter alone asks again
LIVE_NO = [
    (r'does anything build or go live', 'no'),
    (r'type its name \(no, nothing goes live here\)', 'no, nothing goes live here'),
]
REACH_NO = [  # the question set-up asks where a tool's guard is not shown, and the words the owner then types
    (r'A model tool whose guard is not yet shown', 'no'),
    (r'type its name \(no, nothing here reaches a cloud\)', 'no, nothing here reaches a cloud'),
]
GO_ON = (r'type exactly: go on', 'go on')
HERE_ANYWAY = (r'Set up here anyway', 'yes')  # the project's own tool folder holds a hook: the owner says yes
FINISH = [
    (r'Hide these files from the kit', 'y'),
    (r'Is this table right', 'y'),
    (r'Write it', 'y'),
    (r'Send the settings to GitHub now', 'y'),
]
TYPED_PRACTICE = [GO_ON, HERE_ANYWAY, SAME, ONE_FAMILY, TWO, PRACTICE, LIVE] + FINISH
TYPED_REAL = [GO_ON, HERE_ANYWAY, SAME, ONE_FAMILY, TWO, *REAL, LIVE_NO[0]] + FINISH[:3] + [LIVE_NO[1], FINISH[3]]
# what the owner types with no answers file: every question set-up asks, in the order it asks them
TYPED_NO_FILE = [
    SAME,
    (r'must never appear', 'none'),
    (r'Which tool is this chat', 'claude'),
    (r'Model that reviews specs and code', 'claude'),
    ONE_FAMILY,
    (r'account or app that lands work', 'bot-merge'),
    (r'account the builder AI uses', 'bot-build'),
    (r'the second account, the one the reviewing AI', 'bot-review'),
    TWO,
    (r'GitHub name you are signed in with', 'the-owner'),
    (r'GitHub login will you approve under', 'owner'),
    *REAL,
    (r'does anything build or go live', 'no'),
    (r'cloud account or a server, where', 'no'),
    (r'Which commands must stay green', '-', 'again'),
    (r'Agents will run these package scripts by name', '-', 'again'),
    (r'Which must run for the tests', '-', 'again'),
    (r'tests use a database', 'n', 'again'),
    (r'Hide these files from the kit', 'y'),
    (r'Numbers of the lines you want to be asked about', '3'),  # the line about the AI tools: asked, not decided
    (r'Model that writes specs and builds code', 'claude'),
    (r'before they count as stuck', ''),
    (r'Is this table right', 'y'),
    (r'Write it', 'y'),
    (r'type its name \(no, nothing here reaches a cloud\)', 'no, nothing here reaches a cloud'),
    LIVE_NO[1],
    FINISH[3],
]
# the sentences of the page the steps quote (each is checked to be on the page)
LOOK = 'the look reads the project, says "What I found" and what Kilburn would do, and writes nothing'
LOOK_FILE = (
    'The chat does not run it without that file, because the look asks its question at a terminal and a chat has none.'
)
YES = '`factory fresh --yes` carries the plan out; it is yours to type at your own terminal'
NOTE = 'Set-up writes a short note for tomorrow in your project, and `factory comeback` writes it again'
NOTE_LINE = 'prints the first line for the next conversation.'
NOTE_FILE = "The note is one file in the project's `.factory/work/handover` folder, named after the project's folder."


def says(sentence):
    """The page's own sentence, checked to be on the page: a quotation here cannot rot away from the page."""
    assert sentence in PAGE, 'the walk quotes a sentence that docs/FIRST-DAY.md no longer holds: %r' % sentence
    return 'FIRST-DAY.md says: "%s"' % sentence


SAY_THE_PLAN = (r'type its name \((in-place-\w+)\)', lambda m: m.group(1))  # the owner types the plan's name


def the_plan(look):
    """[`--plan`, NAME]: the plan the look printed (`--yes` carries out that plan only), or [] when it names none."""
    found = re.search(r"--plan (?:'([^']+)'|(\S+))", look.out)
    return ['--plan', found.group(1) or found.group(2)] if found else []


def lines(out, start):
    return [x for x in out.split('\n') if x.startswith(start)]


class TheDay(unittest.TestCase):
    """Base: a Day on a shape, kept for the tests of the class (the walk runs once, in `setUpClass`)."""

    day = None

    @classmethod
    def tearDownClass(cls):
        if cls.day is not None:
            cls.day.close()

    def holds(self, ok, page, why):
        if not ok:
            self.fail('%s\n  but: %s\n\n%s' % (page, why, self.day.transcript()))

    def no_problem(self, tag, skip=()):
        found = self.day.problems(tag, skip)
        self.holds(not found, 'every command keeps the property "%s"' % tag, '; '.join('%s: %s' % x for x in found))

    def tail(self, r, n=300):
        return 'it exited %s and ended with %r' % (r.code, r.out[-n:])

    def problem_lines(self, r):
        return [x for x in r.out.split('\n') if x.startswith('PROBLEM')]


def properties(cls):
    """The properties that hold of EVERY command of a walk, as one test each (a known fault is marked on its own)."""
    for tag, name in (
        ('traceback', 'no_traceback'),
        ('long line', 'no_line_over_the_limit'),
        ('slow', 'no_command_over_its_bound'),
        ('read-only wrote', 'a_read_only_command_writes_nothing'),
        ('wrote outside', 'nothing_is_written_outside_the_project_the_home_and_the_temp_folder'),
        ('network', 'no_command_reaches_the_network'),
        ('silent', 'a_line_of_progress_at_least_every_thirty_seconds'),
    ):
        setattr(cls, 'test_' + name, lambda self, tag=tag: self.no_problem(tag))
    return cls


def once(text):
    """`text` with its numbers and paths made alike, to compare two sentences that differ only by them."""
    return re.sub(r'/tmp/firstday-[\w.-]+|\b[0-9a-f]{8,}\b|\d+', '#', text)


MARKS = []  # [(reason, test id, still fails)] of the marked tests that have run in this process


def noted(test_id, still_fails):
    """One line to the file `tests/push.py` names in FIRSTDAY_MARKS_LOG, if it names one: how the marked test ended (the
    upload's closing lines say how many marks stand and how many are stale)."""
    path = os.environ.get('FIRSTDAY_MARKS_LOG')
    if path and '<locals>' not in test_id:  # a mark made inside a test of the mark itself is no fault of the project
        try:
            with open(path, 'a') as f:
                f.write('%s %s\n' % ('fails' if still_fails else 'stale', test_id))
        except OSError:  # a run as another user cannot write the file: the count is not kept, the test is not failed
            pass


def known_fault(reason):
    """Marks a test of a fault that is confirmed, reported and not yet fixed. The test PASSES whether the fault is still
    there or already fixed: it runs, an assertion that fails is swallowed and counted ("still fails"), a pass is counted
    too ("fixed: the mark is stale, remove it"). (`expectedFailure` would turn a fixed fault into an unexpected success,
    and fail the fast set of whoever fixed it.) Only a failed assertion is swallowed: an error in the test itself
    is not.
    A mark whose test passes is stale: remove it. `python3 tests/firstday_marks.py` prints the table of marks."""

    def mark(test):
        @functools.wraps(test)
        def run(self):
            try:
                test(self)
            except AssertionError:
                MARKS.append((reason, self.id(), True))
                noted(self.id(), True)
                return
            MARKS.append((reason, self.id(), False))
            noted(self.id(), False)

        run.__known_fault__ = reason
        return run

    return mark


def marks_table(modules=None):
    """Runs the walks that carry marks and returns the table: one line for each mark, with whether it still fails at
    this tip. (The module names default to every first-day walk but the slow one, which carries none.)"""
    names = modules or [
        'test_the_whole_first_day',
        'test_the_whole_first_day_clean',
        'test_the_whole_first_day_own_way',
        'test_the_whole_first_day_empty',
        'test_the_whole_first_day_card',
        'test_the_whole_adoption',
    ]
    del MARKS[:]
    suite = unittest.TestSuite()
    for name in names:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName(name))
    unittest.TextTestRunner(stream=io.StringIO()).run(suite)
    rows = sorted(MARKS, key=lambda m: m[1])
    out = [
        '%-12s %s\n             %s' % ('STILL FAILS' if bad else 'FIXED: remove the mark', t, reason)
        for reason, t, bad in rows
    ]
    stale = sum(1 for _, _, bad in rows if not bad)
    out.append(
        '%d mark(s), %d still fail, %d stale (a mark whose test passes is stale: remove it)'
        % (len(rows), len(rows) - stale, stale)
    )
    return '\n'.join(out), stale


# the default arrangement: Claude Code builds and Codex reviews (no `builder_model` or `reviewer_model`), and
# the owner declines to allow one family for both: the state a real owner meets first on a project with deploy files
DEFAULT_ARRANGEMENT = {k: v for k, v in ANSWERS.items() if k not in ('builder_model', 'reviewer_model')}
DECLINED = (r'Allow one model family for both', 'n')
REACH_KEPT = (r'A model tool whose guard is not yet shown', '')  # Enter: the answer stays yes, the stop stands
