"""An agent is told to run the factory's commands in a form the guard lets through: the guard runs no command named by
a variable, so the skills every agent gets say to print the kit's folder once and write it out in full."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_hook import Ctx, bash

from sfk import agents, hook
from sfk.common import DEFAULTS, merge


class TheKitsFolderWrittenOut(unittest.TestCase):
    def setUp(self):
        self.c = Ctx(FACTORY_KIT=str(agents.KIT))

    def allowed(self, cmd):
        return hook.check(bash(cmd), self.c.ctx)['decision'] == 'allow'

    def test_every_role_is_told_how_and_the_way_it_is_told_is_let_through(self):
        cfg = merge(DEFAULTS, {})
        for role in agents.ROLE_SKILLS:
            with self.subTest(role):
                self.assertIn(
                    'run `echo $FACTORY_KIT` once and write the folder it prints out in full',
                    agents.skills(self.c.root, cfg, role),
                )
        self.assertTrue(self.allowed('echo $FACTORY_KIT'))
        self.assertTrue(self.allowed('python3 %s/scripts/factory.py inbox ask "which way?"' % agents.KIT))

    def test_the_form_named_by_the_variable_is_refused_as_the_skill_says(self):
        self.assertFalse(self.allowed('python3 $FACTORY_KIT/scripts/factory.py inbox ask "which way?"'))


if __name__ == '__main__':
    unittest.main()
