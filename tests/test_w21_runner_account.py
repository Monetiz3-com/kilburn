"""The runner's account is believed when it marks a head, so no agent may hold it: refused at the settings check, in
plain words, through the command's own entry (`factory.ready`), and the page believes only the named makers."""

import copy
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import factory

from fake import CFG
from sfk import common
from sfk.common import FactoryError


class TheRunnerIsNoAgent(unittest.TestCase):
    def cfg(self, **accounts):
        cfg = copy.deepcopy(CFG)
        cfg['accounts'].update(accounts)
        return cfg

    def test_a_runner_that_is_an_agent_account_is_refused_in_words_for_each_agent(self):
        for role in ('builder', 'reviewer', 'reviewer2'):
            cfg = self.cfg(runner=CFG['accounts'][role].upper())  # the same login in another case
            said = ' '.join(common.config_problems(cfg))
            self.assertIn('accounts.runner must not be the builder, reviewer or reviewer2 account', said, role)

    def test_the_command_that_starts_the_runner_refuses_it(self):
        cfg = self.cfg(runner=CFG['accounts']['builder'])
        with mock.patch.object(factory, 'config_path', lambda *a: Path(__file__)):  # a settings file is there
            with self.assertRaises(FactoryError) as why:
                factory.ready(cfg)
        self.assertIn('accounts.runner must not be', str(why.exception))

    def test_a_runner_of_its_own_or_the_merger_account_is_fine(self):
        self.assertEqual([x for x in common.config_problems(self.cfg(runner='the-runner')) if 'runner' in x], [])
        merger = CFG['accounts']['merger']
        self.assertEqual([x for x in common.config_problems(self.cfg(runner=merger)) if 'runner' in x], [])


if __name__ == '__main__':
    unittest.main()
