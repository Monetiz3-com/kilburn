"""The runner starts no agent while the rules on main are ones the machine refuses to judge by (a value of the wrong
type, a setting that is not an object): nothing could land, and the page says the factory is stopped.."""

import copy
import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from fake import CFG, FakeGitHub
from helpers import repo_with_origin, sh
from sfk import runner


class RulesOnMain(unittest.TestCase):
    def tick(self, settings):
        _, root = repo_with_origin()
        (root / '.factory').mkdir(exist_ok=True)
        (root / '.factory' / 'config.json').write_text(settings)
        sh('git', 'add', '-A', cwd=root)
        sh('git', 'commit', '-q', '-m', 'settings', cwd=root)
        sh('git', 'push', '-q', 'origin', 'HEAD:main', cwd=root)
        sh('git', 'fetch', '-q', 'origin', cwd=root)
        return runner.tick(FakeGitHub(), copy.deepcopy(CFG), root)

    def test_a_value_of_the_wrong_type_on_main_starts_no_agent_and_says_why(self):
        lines = self.tick(json.dumps({'merge_mode': 7}))
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith('no agent starts: rules on main'), lines)

    def test_settings_that_are_not_an_object_start_none_either(self):
        lines = self.tick('[]')
        self.assertTrue(lines[0].startswith('no agent starts: '), lines)

    def test_settings_that_are_fine_do_not_stop_the_tick(self):
        lines = self.tick(json.dumps({'merge_mode': 'job'}))
        self.assertFalse(any(x.startswith('no agent starts: rules on main') for x in lines), lines)


if __name__ == '__main__':
    unittest.main()
