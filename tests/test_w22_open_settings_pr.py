"""One open settings pull request, two writers (set-up's answers, a fresh start's duties): each adds its own part to
what the pull request already holds, in either order, and says what it kept."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import older
from onboarding import publish

from fake import FakeGitHub

PATH = '.factory/config.json'
MAIN = {'main': 'main', 'a': 1}
DUTIES = [{'duty': 'keep_the_old_queue_off'}]
SETUP = older.stamp(
    dict(MAIN, a=2, approval_store='records')
)  # set-up's answers: it changed `a` and named a records folder
FRESH = dict(MAIN, fresh_duties=DUTIES)  # a fresh start: main's file and its duties


class Two(unittest.TestCase):
    def setUp(self):
        self.gh, self.said = FakeGitHub(), []
        self.gh.create_branch('main', 'x')
        self.gh.pushed['main'][PATH] = json.dumps(MAIN) + '\n'

    def write(self, body):
        n = publish.open_settings_pr(self.gh, 'main', [(PATH, json.dumps(body) + '\n')], self.said.append)
        return n, json.loads(self.gh.pushed['factory/setup'][PATH])

    def test_a_fresh_start_then_set_up_keeps_the_duties(self):
        first, _ = self.write(FRESH)
        second, held = self.write(SETUP)
        self.assertEqual(first, second)  # the one pull request
        self.assertEqual(held['kit_setup'], older.digest(held))  # still the kit's own file, stamped for what it holds
        held.pop('kit_setup')
        want = {k: v for k, v in dict(SETUP, fresh_duties=DUTIES).items() if k != 'kit_setup'}
        self.assertEqual(held, want)
        self.assertTrue(any('already held fresh_duties' in x for x in self.said), self.said)

    def test_set_up_then_a_fresh_start_keeps_the_answers(self):
        first, _ = self.write(SETUP)
        second, held = self.write(FRESH)
        self.assertEqual(first, second)
        self.assertEqual(held.pop('kit_setup'), older.digest(held))  # restamped for what it now holds
        self.assertEqual(
            held, {k: v for k, v in dict(SETUP, fresh_duties=DUTIES).items() if k != 'kit_setup'}
        )  # `a`: 2
        self.assertTrue(any('already held' in x and 'approval_store' in x for x in self.said), self.said)

    def test_a_key_this_write_changes_is_its_own_and_a_file_that_is_not_an_object_is_written_as_it_is(self):
        self.write(SETUP)
        _, held = self.write(dict(MAIN, a=3))
        self.assertEqual(held['a'], 3)
        self.assertEqual(publish.joined('{}', '[1]', '[2]\n'), ('[2]\n', []))


if __name__ == '__main__':
    unittest.main()
