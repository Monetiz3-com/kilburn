"""Small points of set-up, through `wizard.run` and the settings check: the settings of the project's own are named in
the summary, a clash of roles names the roles and the login once, a name the owner approves under that an AI uses is
refused in one clean sentence, and the first cost line is said before the first question and measures the tree once."""

import json
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import older
from test_chat_words_in_setup import Setup

from helpers import sh
from sfk import common


class TheOwnSettingsAreNamed(Setup):
    def test_each_key_kept_is_named_in_the_summary_with_the_word_to_correct_a_misspelling(self):
        (self.root / '.factory').mkdir(exist_ok=True)
        (self.root / '.factory' / 'config.json').write_text(
            json.dumps({'repo': 'acme/widgets', 'require_two_familes': True, 'landr': 'x'})
        )
        self.by_hand([('Write it', 'n')])
        said = self.said()
        self.assertIn('Kept as yours, and not read by the factory: landr, require_two_familes', said)
        self.assertIn('If one is a misspelling of a setting, correct it', said)


class TheClashOfRoles(unittest.TestCase):
    def problems(self, **accounts):
        cfg = json.loads(json.dumps(common.DEFAULTS))
        cfg['accounts'] = dict(
            {'builder': 'b-one', 'reviewer': 'r-one', 'reviewer2': 'r-two', 'merger': 'm-one', 'runner': 'run-one'},
            **accounts,
        )
        return [p for p in common.config_problems(cfg) if 'GitHub accounts' in p]

    def test_it_names_the_roles_and_the_login_once_each(self):
        said = self.problems(reviewer='same-login', merger='same-login')
        self.assertEqual(len(said), 1, said)
        self.assertIn('the roles reviewer and merger share the account same-login', said[0])
        two = self.problems(builder='x', reviewer='x', reviewer2='y', merger='y')
        self.assertEqual(len(two), 2, two)
        self.assertTrue(any('builder and reviewer share the account x' in p for p in two))
        self.assertTrue(any('reviewer2 and merger share the account y' in p for p in two))

    def test_distinct_accounts_are_no_clash(self):
        self.assertEqual(self.problems(), [])


class TheOwnerNameThatAnAIUses(Setup):
    def test_it_is_refused_in_one_clean_sentence(self):
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as caught:
            self.by_hand([('approve under', 'acme-lander')])
        text = str(caught.exception)
        self.assertEqual(text.count('is an account the AIs use'), 1)
        self.assertNotIn('and it must differ from the accounts the AIs use', text)
        self.assertIn('acme-lander is an account the AIs use (it is the merger account)', text)


class TheCostLines(Setup):
    def test_the_first_is_said_before_the_first_question(self):
        marks = []
        self.by_hand(
            [('GitHub repository', lambda: marks.append(len(self.lines)) or 'acme/widgets'), ('Write it', 'n')]
        )
        before = '\n'.join(self.lines[: marks[0]])
        self.assertTrue(
            'Before the first card, set-up runs your tests' in before
            or 'The cost of running your tests is not known yet.' in before,
            before,
        )

    def test_a_very_large_tree_is_measured_once_for_both_lines(self):
        root = Path(self.root)
        (root / 'big.bin').write_bytes(b'x' * 10)
        sh('git', 'add', 'big.bin', cwd=root)
        calls = []
        real = Path.stat

        def counting(self, *a, **k):
            calls.append(self.name)
            return real(self, *a, **k)

        older.SIZES.clear()
        with mock.patch.object(Path, 'stat', counting):
            older.costs(root, {'parallel': 2})
            first = calls.count('big.bin')
            older.costs(root, {'parallel': 2})
        self.assertGreater(first, 0)
        self.assertEqual(calls.count('big.bin'), first)  # the second line measured nothing again


if __name__ == '__main__':
    unittest.main()
