"""An old plan's own ids, carried over beside the kit's, through the real `factory oldplan take` on scratch projects."""

import re
import signal
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_w22_fs_42 as base
from chatstart import planconvert
from freshstart import oldids

from sfk.common import FactoryError

PLAN = (
    '# Plan\n\n- [ ] PAY-1 Users can pay by card.\n- [x] [PAY-2](https://tracker/PAY-2) Staff can refund an order'
    '\n- PAY-3: Users can search the shop.\n'
)
PRD = 'docs/program/PRD.md'


class Late(unittest.TestCase):
    def under_alarm(self, seconds, fn):
        """`fn()` with an alarm: a mutant that hangs fails this test instead of hanging the run."""

        def late(*_):
            raise AssertionError('took more than %d seconds' % seconds)

        old = signal.signal(signal.SIGALRM, late)
        signal.alarm(seconds)
        try:
            return fn()
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)


def take(plan, pattern=r'PAY-\d+'):
    t = tempfile.TemporaryDirectory()
    p = base.project(t.name)
    (p / 'plan.md').write_text(plan)
    code, out = base.factory(p, 'oldplan', 'take', 'plan.md', '--pattern', pattern)
    return t, p, code, out


class OldIds(Late):
    def test_a_plan_whose_ids_look_like_the_kits_is_refused_before_anything_is_stored(self):
        t, p, code, out = take('# Plan\n\n- R-1: Users can pay.\n- R-2: Users can search.\n', r'R-\d+')
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 1, out)
        self.assertIn("own ids look like the kit's", out)
        self.assertEqual(base.stored(p), base.stored(base.project(tempfile.mkdtemp())))

    def test_the_collision_check_removed_keeps_the_clash(self):
        text = '# Plan\n\n- R-1: Users can pay.\n'
        self.assertTrue(planconvert.refusal('plan.md', text, r'R-\d+'))
        with mock.patch.object(oldids, 'KIT', re.compile('nothing')):
            self.assertEqual(planconvert.refusal('plan.md', text, r'R-\d+'), '')

    def test_the_collision_is_found_after_folding_case_and_width(self):
        for pattern, text in ((r'[Rr]-\d+', 'r-1 a\n'), ('\uff32-\\d+', '\uff32-1 a\n')):
            self.assertIn("look like the kit's", oldids.pattern_refusal(text, pattern), pattern)

    def test_an_id_after_a_checkbox_or_inside_a_link_is_recognised_and_kept_as_was(self):
        t, p, code, out = take(PLAN)
        self.addCleanup(t.cleanup)
        self.assertEqual(code, 0, out)
        prd = Path(p, PRD).read_text()
        quote = r'from the old plan, quoted: \u201c%s\u201d \(was, in the old plan: %s\)'
        self.assertRegex(prd, r'- R-\d+: \[ \] ' + quote % (r'Users can pay by card\.', 'PAY-1'))
        self.assertRegex(prd, r'- R-\d+: \[x\] ' + quote % ('Staff can refund an order', 'PAY-2'))
        self.assertRegex(prd, quote % (r'Users can search the shop\.', 'PAY-3') + r' \(spec')
        self.assertNotIn('](https://tracker', prd)

    def test_an_id_that_is_a_link_is_the_id_and_the_rest_of_a_link_is_left_whole(self):
        pat = r'PAY-\d+'
        got = lambda text: planconvert.prepare(text, pat).splitlines()[0]  # noqa: E731
        self.assertEqual(
            got('- [PAY-2](https://t/PAY-2) Staff'),
            '- from the old plan, quoted: \u201cStaff\u201d (was, in the old plan: PAY-2)',
        )
        for whole, kept in (
            ('[the ticket](https://t/PAY-2) Staff', '](https://t/PAY-2) Staff'),
            ('![PAY-2](img/PAY-2.png) Staff', '![PAY-2](img/PAY-2.png) Staff'),
            ('[x](https://t/a(1)/PAY-2) Staff', 'https://t/a(1)/PAY-2) Staff'),
            ('[x][r1] Staff', 'r1] Staff'),
        ):
            line = got('- ' + whole)
            self.assertIn(kept, line)
            self.assertNotIn('was, in the old plan', line)
            self.assertNotIn('in the old plan: PAY', line)

    def test_the_link_reading_removed_leaves_the_link_behind(self):
        with mock.patch.object(
            oldids, 'CHILD', oldids.CHILD.replace('line = link.sub(lambda m: m.group(1), line) if link else line', '')
        ):
            self.assertIn('](', planconvert.prepare('- [PAY-2](https://t/PAY-2) Staff\n', r'PAY-\d+'))

    def test_a_pattern_too_slow_on_the_text_stops_the_conversion_and_stores_nothing(self):
        text = 'a' * 40 + 'b\n'
        with mock.patch.object(oldids, 'SECONDS', 1):
            self.assertIn('too slow', self.under_alarm(20, lambda: oldids.pattern_refusal(text, r'(a+)+$')))
            with self.assertRaises(FactoryError):
                self.under_alarm(20, lambda: planconvert.prepare(text, r'(a+)+$'))

    def test_a_reader_that_does_not_start_is_said_so_and_not_blamed_on_the_pattern(self):
        import subprocess

        with mock.patch.object(oldids, 'run', return_value=subprocess.CompletedProcess([], 127, '', 'gone')):
            why = oldids.pattern_refusal('PAY-1\n', r'PAY-\d+')
        self.assertIn('could not start the reader on this computer', why)
        self.assertNotIn('not a pattern', why)

    def test_no_more_than_two_thousand_matches_are_kept(self):
        hits = oldids.scan('PAY-1 ' * 2500 + '\n', r'PAY-\d+', 'R-0')[0]
        self.assertEqual(len(hits), 2000)

    def test_a_long_pattern_and_a_leading_flag_are_refused_with_a_sentence(self):
        self.assertIn('longer than', oldids.pattern_refusal('PAY-1\n', 'P' * 300))
        self.assertIn('flag', oldids.pattern_refusal('pay-1\n', r'(?i)pay-\d+'))
        self.assertIn('flag', oldids.pattern_refusal('pay-1\n', r'(?i:pay)-\d+'))
        self.assertEqual(oldids.pattern_refusal('PAY-1\n', r'(?:PAY)-\d+'), '')
        with mock.patch.object(oldids, 'MOST_PATTERN', 10**6):
            self.assertEqual(
                oldids.pattern_refusal('PAY-1\n', 'P' * 300),
                'Your pattern matched no requirement: I keep nothing and say so.',
            )

    def test_an_old_id_is_never_bare_in_a_requirements_text(self):
        t, p, code, out = take(PLAN)
        self.addCleanup(t.cleanup)
        for line in Path(p, PRD).read_text().splitlines():
            if line.startswith('- R-'):
                self.assertNotRegex(
                    re.sub(r'\((?:was, )?in the old plan: [^)]*\)', '', line.split('(spec')[0]), r'\bPAY-\d'
                )

    def test_a_second_run_with_no_pattern_keeps_the_ids_and_the_marks(self):
        t, p, code, out = take(PLAN)
        self.addCleanup(t.cleanup)
        first = Path(p, PRD).read_text()
        code, out = base.factory(p, 'plan', 'ids', 'docs/plan/functional/plan.md')
        self.assertEqual(code, 0, out)
        self.assertEqual(Path(p, PRD).read_text(), first)


if __name__ == '__main__':
    unittest.main()
