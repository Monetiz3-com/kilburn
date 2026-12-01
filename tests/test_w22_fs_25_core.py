"""`family_check`: the plan's critique and check are not run by the family that wrote the plan (the family the chat
stated), unless the owner allowed one family on both sides. Through the runner's step on a plan card."""

import unittest

import _paths  # noqa: F401

import test_plan_card as base

from sfk import setupstops


class Judge(base.PlanCard):
    def run_round(self, **cfg):
        self.cfg.update(cfg)
        self.open_card()
        world = base.Checker(self.gh)
        return world, self.tick(world, 2)

    def test_the_checker_of_the_writers_own_family_is_refused_and_the_family_is_named(self):
        world, out = self.run_round(chat_family='claude', require_two_families=True)
        self.assertEqual(world.ran, 0, out)
        self.assertTrue(any('written by claude' in x and 'run by claude too' in x for x in out), out)

    def test_the_tool_is_known_by_the_family_the_model_entry_names(self):
        world, out = self.run_round(chat_family='codex', require_two_families=True)  # the plan checker is claude: fine
        self.assertEqual(world.ran, 1, out)

    def test_one_family_on_both_sides_the_owner_allowed_runs(self):
        world, out = self.run_round(chat_family='claude', require_two_families=False)
        self.assertEqual(world.ran, 1, out)

    def test_with_two_families_required_a_family_not_stated_is_a_refusal_that_names_no_none(self):
        world, out = self.run_round(chat_family='', require_two_families=True)
        self.assertEqual(world.ran, 0, out)
        self.assertTrue(any('is not known' in x and 'say which tool this chat is' in x for x in out), out)
        self.assertFalse(any('by none' in x for x in out), out)

    def test_with_one_family_allowed_a_family_not_stated_runs(self):
        world, out = self.run_round(chat_family='', require_two_families=False)
        self.assertEqual(world.ran, 1, out)


class Pure(unittest.TestCase):
    def test_the_refusal_and_the_names(self):
        self.assertIn('codex', setupstops.family_check('codex', 'gpt'))
        self.assertIsNone(setupstops.family_check('codex', 'claude'))
        self.assertIsNone(setupstops.family_check('claude', 'claude', allowed=True))
        self.assertIsNone(setupstops.family_check('', '', allowed=True))
        self.assertIn('not known', setupstops.family_check('', ''))
        self.assertIn('not known', setupstops.family_check('claude', ''))
        self.assertIn('not known', setupstops.family_check('claude', 'mystery'))

    def test_the_refusal_carries_its_remedy_and_doctor_can_ask_for_it(self):
        from chatstart import family

        said = setupstops.family_check('', 'claude')
        self.assertIn('factory precheck --tool claude', said)
        self.assertIn('chat_family', said)
        self.assertIn('factory precheck --tool', family.missing({}))
        self.assertEqual(family.missing({'chat_family': 'codex'}), '')
        self.assertIn('not set', family.missing({'chat_family': 'x'}))

    def test_the_names_are_made_plain_before_they_are_compared(self):
        for spelled in (' Claude', 'CLAUDE-3', '\uff43\uff4c\uff41\uff55\uff44\uff45', 'cla\u200bude', 'claude\u2060'):
            self.assertEqual(setupstops.tool_of(spelled), 'claude', spelled)
            self.assertIn('claude', setupstops.family_check('claude', spelled))
        for spelled in ('GPT-5', 'OpenAI', 'codex-mini', ' Codex'):
            self.assertEqual(setupstops.tool_of(spelled), 'codex', spelled)
        self.assertEqual(setupstops.tool_of(None), '')

    def test_the_owner_is_told_plainly_when_one_family_judges_the_plan(self):
        from chatstart import family

        self.assertIn('one family does both', family.sentence('claude', 'claude', 'claude'))
        self.assertNotIn('one family does both', family.sentence('codex', 'claude', 'codex'))


if __name__ == '__main__':
    unittest.main()
