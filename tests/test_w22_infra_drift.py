"""The drift check through the machine's pass: a stand-in drift command writes a plan where FACTORY_INFRA_PLAN says; a
plan with something made, changed, removed or replaced is a difference (any other exit code is a failed check, not a
difference). One urgent card per run of drift, however many passes repeat it; a fixed drift ends the run and a later
one opens a new card; nothing is applied; a merge halt and no command run no check."""

import json
import os
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import words
from infra_stand_in import read, says, start  # noqa: F401
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import common, halts, mergejob


class Drifted(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.hour = 0
        mock.patch.dict(
            os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': self.at(0)}
        ).start()
        start({'infra.plan': types.SimpleNamespace(read=read, words=lambda p: 'Outside the factory: %(note)s' % p)})
        tmp = Path(tempfile.mkdtemp())
        self.state, self.log = tmp / 'account.json', tmp / 'log'
        self.set(made=0, changed=0, removed=0, note='nothing')
        self.rules = {
            'test_cmd': 'true',
            'page_issue': 7,
            'owners': ['olive'],
            'infra_backend': 's3://state/prod',
            'infra_show_cmd': 'cat "$FACTORY_INFRA_PLAN"',
            'infra_drift_hours': 24,
            'infra_drift_cmd': 'echo ran >> "%s"; cat "%s" > "$FACTORY_INFRA_PLAN"; ' % (self.log, self.state)
            + 'exit $(cat "%s.code" 2>/dev/null || echo 0)' % self.state,
        }
        self.start()

    def start(self, **more):
        self.p = Project(dict(self.rules, **more), files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')

    def at(self, hour):
        return '2030-01-%02dT%02d:00:00Z' % (1 + hour // 24, hour % 24)

    def set(self, **plan):
        self.state.write_text(json.dumps(plan))

    def later(self, hours=25):
        self.hour += hours
        os.environ['FACTORY_NOW'] = self.at(self.hour)
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def cards(self):
        return [i for i in self.p.gh.issues_.values() if words.DRIFT_TITLE == i.get('title')]

    def ran(self):
        return self.log.read_text().count('ran') if self.log.exists() else 0

    def test_a_difference_opens_one_card_however_many_passes_repeat_it(self):
        self.later(0)
        self.assertEqual((self.cards(), self.ran()), ([], 1))  # no difference: no card
        self.set(made=0, changed=1, removed=0, note='a rule of the firewall was changed by hand')
        for _ in range(3):
            self.later()
        (card,) = self.cards()
        self.assertEqual(self.ran(), 4)
        self.assertIn('a rule of the firewall was changed by hand', card['body'])
        self.assertIn('put it in the code', card['body'])
        self.assertIn('undo it', card['body'])
        self.assertIn('needs the approval of an owner like any plan', card['body'])
        self.assertIn('infra/**', card['body'])

    def test_a_fixed_drift_ends_the_run_and_a_later_one_opens_a_new_card(self):
        self.set(made=0, changed=0, removed=1, note='a bucket was removed by hand')
        self.later(0)
        self.later()
        self.assertEqual(len(self.cards()), 1)
        self.set(made=0, changed=0, removed=0, note='nothing')
        self.later()
        self.set(made=1, changed=0, removed=0, note='a queue was made by hand')
        self.later()
        self.later()
        first, second = sorted(self.cards(), key=lambda i: i['number'])
        self.assertIn('a bucket was removed by hand', first['body'])
        self.assertIn('a queue was made by hand', second['body'])

    def test_it_is_not_checked_again_before_the_hours_have_passed(self):
        self.later(0)
        self.later(23)
        self.assertEqual(self.ran(), 1)
        self.later(1)
        self.assertEqual(self.ran(), 2)

    def test_a_command_that_fails_is_no_difference_and_opens_no_card(self):
        Path(str(self.state) + '.code').write_text('2')
        self.set(made=0, changed=0, removed=0, note='nothing')
        self.later(0)
        self.later()
        self.assertEqual((self.cards(), self.ran()), ([], 2))

    def test_a_halted_merge_job_checks_nothing(self):
        self.set(made=1, changed=0, removed=0, note='by hand')
        halt = common.merge_halt_file(self.p.root)
        halt.parent.mkdir(parents=True, exist_ok=True)
        halt.write_text('halted by a test')
        self.later(0)
        self.assertEqual((self.cards(), self.ran()), ([], 0))
        halts.lift(self.p.gh, self.p.cfg(), self.p.root, 'lander')  # the file and GitHub's mark both
        self.later()
        self.assertEqual((len(self.cards()), self.ran()), (1, 1))

    def test_no_drift_command_does_nothing(self):
        self.start(infra_drift_cmd='')
        self.set(made=1, changed=0, removed=0, note='by hand')
        self.later(0)
        self.later()
        self.assertEqual((self.cards(), self.ran()), ([], 0))

    def test_nothing_is_applied_and_no_plan_is_kept(self):
        self.set(made=1, changed=0, removed=0, note='by hand')
        self.later(0)
        self.assertEqual(list((self.p.root / '.factory' / 'infra').glob('*/plan.bin')), [])


if __name__ == '__main__':
    unittest.main()
