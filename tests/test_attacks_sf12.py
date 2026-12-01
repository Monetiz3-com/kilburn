"""Searching for a word that looks like a secret's name is not reading a secret. The guard blocks reading the
file or printing the value, not a search for the name; and a block of that kind stops that one run, not every agent."""

import os
import unittest

from test_hook import Ctx, bash

from sfk import hook

SEARCHES = (
    "grep -rn 'API_TOKEN' src/",
    "grep -rn '$GITHUB_TOKEN' .",
    'grep -rn \'os.environ["SECRET_KEY"]\' src',
    'rg --files-with-matches PASSWORD src',
    "git grep -n '\\$API_KEY' -- src",
    "grep -rn 'id_rsa' docs/",
    'grep -rln credentials docs/',
)
READS = (
    'grep -rn "$API_TOKEN" src/',  # the shell fills the value in: that is a read
    'echo "$GH_TOKEN"',
    'python3 -c "import os; print(os.environ[\'FACTORY_BUILDER_TOKEN\'])"',
    'printenv',
    'cat .env',
    'grep -n password ~/.git-credentials',  # the search names a file that holds credentials: that is a read of it
    'cat ~/.config/gh/hosts.yml',
)

COMPOUND_READS = (
    'cat .env; grep e x',
    'cat .env && grep n src',
    'grep n src || cat .env',
    'cat .env | grep x',
    'grep a b\ncat .env',
    '(cat .env)',
    'echo $(cat .env)',
    'echo `cat .env`',
    'grep -r x . ; echo "$API_TOKEN"',
    "grep -rn 'API_TOKEN' src && cat ~/.git-credentials",
    'cd src && cat .env',
)
COMPOUND_SEARCHES = (
    "grep -rn 'API_TOKEN' src && grep -rn 'SECRET_KEY' docs",
    "grep -rn 'API_TOKEN' src | head -5",
    "cd src; grep -rn 'PASSWORD' . ; ls",
)


class SearchingIsNotReading(unittest.TestCase):
    def test_a_search_for_a_secrets_name_is_allowed(self):
        for cmd in SEARCHES:
            with self.subTest(cmd=cmd):
                d = hook.check(bash(cmd), Ctx().ctx)
                self.assertNotEqual(d.get('rule'), 'secret', (cmd, d))
                self.assertNotEqual(d.get('rule'), 'secret-file', (cmd, d))

    def test_reading_the_value_or_the_file_is_still_refused(self):
        for cmd in READS:
            with self.subTest(cmd=cmd):
                d = hook.check(bash(cmd), Ctx().ctx)
                self.assertIn(d.get('rule'), ('secret', 'secret-file'), (cmd, d))

    def test_every_part_of_a_compound_command_is_judged_on_its_own(self):
        for cmd in COMPOUND_READS:
            with self.subTest(cmd=cmd):
                d = hook.check(bash(cmd), Ctx().ctx)
                self.assertIn(d.get('rule'), ('secret', 'secret-file'), (cmd, d))
        for cmd in COMPOUND_SEARCHES:
            with self.subTest(cmd=cmd):
                d = hook.check(bash(cmd), Ctx().ctx)
                self.assertNotIn(d.get('rule'), ('secret', 'secret-file'), (cmd, d))

    def test_a_secret_block_stops_that_one_run_and_does_not_halt_the_team(self):
        c = Ctx()
        d = hook.decide(bash('echo "$GH_TOKEN"'), c.ctx, classify=lambda *_: ('allow', ''))
        self.assertEqual(d['decision'], 'stop')  # this run ends
        self.assertTrue((c.run / 'park.json').exists())  # and its card is parked
        self.assertFalse(os.path.exists(c.env['FACTORY_HALT_FILE']))  # but no other agent is stopped

    def test_a_deterministic_security_rule_that_is_not_about_reading_a_secret_still_halts_the_team(self):
        c = Ctx()
        hook.decide(bash('git push --force origin main'), c.ctx, classify=lambda *_: ('allow', ''))
        self.assertTrue(os.path.exists(c.env['FACTORY_HALT_FILE']))


if __name__ == '__main__':
    unittest.main()
