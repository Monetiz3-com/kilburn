"""A paused staging still tests main: a version that fails its own tests is not staged to end the pause, and is not
offered. Nothing here runs in a real account: the hosting steps are shell scripts."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_mergejob import FEATURE, Project
from test_release import script

from sfk import mergejob, release


class PausedStagingStillTestsMain(unittest.TestCase):
    def test_a_main_that_fails_its_tests_is_not_staged_while_landings_are_paused(self):
        self.addCleanup(mock.patch.stopall)
        tmp = Path(tempfile.mkdtemp())
        log, flag = tmp / 'staged', tmp / 'ok'
        p = Project(
            {
                'test_cmd': 'true',
                'page_issue': 7,
                'staging_cmd': script('echo staged >> "%s"' % log),
                'verify_cmd': script('test -f "%s"' % flag),
                'production_cmd': script('true'),
            },
            files=FEATURE,
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_GRADE_WRAPPER': '["env"]'},
        ).start()

        def machine():
            return mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)

        machine()  # staged, and its check fails: landings are paused
        self.assertIn('paused', release.paused(p.gh, p.cfg(), p.root))
        flag.write_text('')  # the check would pass now
        cfg = json.loads((p.root / '.factory/config.json').read_text())
        p.main_commit('main goes red', {'.factory/config.json': dict(cfg, test_cmd='false')})
        for _ in range(2):
            machine()
        self.assertEqual(log.read_text().count('staged'), 1, 'a main that fails its own tests was staged')
        self.assertEqual([i for i in release.release_items(p.gh, p.cfg(), p.root) if i['values'] == ['promote']], [])
        p.main_commit('main is fixed', {'.factory/config.json': dict(cfg, test_cmd='true')})
        machine()
        self.assertEqual(log.read_text().count('staged'), 2)  # a green main is staged and ends the pause
        self.assertEqual(release.paused(p.gh, p.cfg(), p.root), '')


class FirstPass(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.tmp = Path(tempfile.mkdtemp())
        self.log = self.tmp / 'staged'
        self.p = Project(
            {
                'test_cmd': 'false',
                'page_issue': 7,
                'staging_cmd': script('echo staged >> "%s"' % self.log),
                'verify_cmd': script('true'),
                'production_cmd': script('true'),
            },
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_GRADE_WRAPPER': '["env"]'},
        ).start()

    def test_a_failing_main_is_not_staged_or_offered_on_the_very_first_pass(self):
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertFalse(self.log.exists())
        self.assertEqual(release.release_items(self.p.gh, self.p.cfg(), self.p.root), [])


if __name__ == '__main__':
    unittest.main()
