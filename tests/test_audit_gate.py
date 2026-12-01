""" "a gate slower than the default limit is given the measured one", proved from `adopt` through a
machine pass: adopt times the gate, the operator puts the number it says into the rules on main, and the machine
pass grades with the limit that number gives."""

import json
import os
import re
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt

from fake import CFG  # noqa: F401  (puts scripts/ on the path)
from sfk import mergejob


class A13MeasuredGateLimit(unittest.TestCase):
    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.p = Project({'test_cmd': 'true', 'page_issue': 7, 'test_timeout_minutes': 30}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def adopt_says(self, seconds):
        """`adopt` on main, its two gate runs taking `seconds` each time the clock is read; the line it prints."""
        real = adopt.timed
        times = iter(seconds)

        def timed(root, cfg, ref, cmd):
            r, _ = real(root, cfg, ref, cmd)
            return r, next(times)

        said = []
        with mock.patch.object(adopt, 'timed', timed):
            with mock.patch.object(adopt, 'must_keep', lambda *a: {'tests': [], 'note': ''}):
                adopt.run(self.p.root, self.p.cfg(), self.p.gh, out=said.append)
        return next(
            (re.search(r'gate_measured_seconds = (\d+)', s).group(1) for s in said if 'gate_measured_seconds' in s),
            None,
        )

    def limit_used_by_a_machine_pass(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.review(pr, 'bot-review', 'APPROVED')
        for ctx in ('factory/scan', 'factory/test'):
            self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        seen = []
        real = mergejob.run

        def run(argv, *a, **kw):
            seen.append(kw.get('timeout'))
            return real(argv, *a, **kw)

        with mock.patch.object(mergejob, 'run', run):
            mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        return seen

    def test_a_slow_gate_adopt_measured_is_given_the_measured_limit_in_the_machine_pass(self):
        measured = self.adopt_says([40.0, 3000.0])
        self.assertEqual(measured, '3000')  # adopt says the number to set
        cfg = json.loads((self.p.root / '.factory/config.json').read_text())
        self.p.main_commit(
            'operator sets what adopt said', {'.factory/config.json': dict(cfg, gate_measured_seconds=int(measured))}
        )
        seen = [t for t in self.limit_used_by_a_machine_pass() if t]
        self.assertIn(100 * 60, seen)  # twice the measured time, not the thirty-minute default
        self.assertNotIn(30 * 60, seen)

    def test_a_fast_gate_keeps_the_default_limit(self):
        measured = self.adopt_says([5.0, 6.0])
        cfg = json.loads((self.p.root / '.factory/config.json').read_text())
        self.p.main_commit(
            'operator sets what adopt said', {'.factory/config.json': dict(cfg, gate_measured_seconds=int(measured))}
        )
        seen = [t for t in self.limit_used_by_a_machine_pass() if t]
        self.assertIn(30 * 60, seen)


if __name__ == '__main__':
    unittest.main()
