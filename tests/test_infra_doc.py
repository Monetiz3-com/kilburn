"""docs/INFRA.md is for the owner: the settings it names are real, the commands it names exist, the file it points at is
there and says it has not been run, and what it says `factory doctor` prints is what the code prints."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from commandline.parser import build_parser
from infra import rolewords, words

from sfk.common import DEFAULTS

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / 'docs' / 'INFRA.md').read_text()
FLAT = ' '.join(PAGE.split())
MOVED = 'the account changed since the plan, so nothing was applied: make the change again so that it is planned again'


def commands():
    sub = next(a for a in build_parser('x', '1')._actions if a.dest == 'cmd')
    return set(sub.choices)


class TheInfraPage(unittest.TestCase):
    def test_every_setting_the_page_names_exists_and_every_infra_setting_is_on_the_page(self):
        named = set(re.findall(r'`(infra_[a-z_]+)`', PAGE))
        self.assertTrue(named, 'the page names its settings')
        self.assertEqual(sorted(n for n in named if n not in DEFAULTS), [])
        self.assertEqual(sorted(k for k in DEFAULTS if k.startswith('infra_') and k not in named), [])

    def test_every_command_the_page_tells_the_owner_to_run_exists(self):
        run = set(re.findall(r'`factory ([a-z-]+)`', PAGE))
        self.assertIn('doctor', run)
        self.assertEqual(sorted(run - commands()), [])

    def test_the_files_it_points_at_exist(self):
        for path in re.findall(r'`((?:cloud|docs)/[A-Za-z0-9_./-]+)`', PAGE):
            self.assertTrue((ROOT / path).is_file(), path)
        for link in re.findall(r'\]\(([A-Z]+\.md)\)', PAGE):
            self.assertTrue((ROOT / 'docs' / link).is_file(), link)

    def test_it_says_in_its_own_words_that_the_roles_have_not_been_run_in_a_real_account(self):
        self.assertIn('have not been run in a real account', FLAT)

    def test_it_tells_the_owner_never_to_paste_the_token_and_what_doctor_prints_is_that_command(self):
        self.assertIn('Never paste a token into a chat or a card', FLAT)
        for sentence in ('stores it, to be run in your own terminal', 'never asks you for the value and never sees it'):
            self.assertIn(sentence, FLAT)
        fix = rolewords.store_fix({'secret': 'CF_APPLY'})
        self.assertIn('in your own terminal, not in a chat', fix)
        self.assertIn('the factory never sees it', fix)
        self.assertIn('--name factory/CF_APPLY', fix)

    def test_it_says_what_is_refused_outright_in_the_words_of_the_refusal_list(self):
        for word in ('data store', 'DNS zone', 'second, separate yes of an owner', 'unknown'):
            self.assertIn(word, FLAT)

    def test_what_it_says_of_the_flow_is_what_the_sentences_the_machine_prints_say(self):
        said = {
            MOVED: words.MOVED,
            'the second, separate yes of an owner': words.NEEDS_SECOND,
            'put it in the code': words.DRIFT_WHY,
            words.ONCE: words.ONCE,
            'no infrastructure plan or apply runs until': words.PAUSED,
            'a plan that goes back, which needs the approval of an owner like any plan': words.DRIFT_WHY,
        }
        for phrase, source in said.items():
            self.assertIn(phrase, ' '.join(source.split()), phrase)
            self.assertIn(phrase, FLAT, phrase)


if __name__ == '__main__':
    unittest.main()
