"""The grading of old instruction files is asked in set-up and its answers are the owner's own typed words; doctor says
a clashing skill of the owner's; a computer check that finds a problem stops set-up on the answers route unless the
owner types the words to go on."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import precheck, setupsays, skillclash
from onboarding import setup, wizard
from test_chat_words_in_setup import FILE, Setup

from helpers import sh
from sfk.common import FactoryError


class OldInstructionFiles(Setup):
    def plant(self):
        (self.root / '.claude').mkdir()
        (self.root / '.claude' / 'settings.json').write_text('{"hooks": {}}\n')
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'an old tool folder', cwd=self.root)

    def test_set_up_lists_the_old_files_and_the_owners_typed_answer_is_what_is_written(self):
        self.plant()
        self.by_hand([('Hide these files', 'n'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertIn('.claude/settings.json', self.said())
        self.assertEqual(self.written()['surface_choice'], 'visible')
        self.setUp()
        self.plant()
        self.by_hand([('Hide these files', 'y'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertEqual(self.written()['surface_choice'], 'hidden')

    def test_each_of_the_owners_choices_about_old_files_is_refused_from_a_file(self):
        for key in ('hide_old_files', 'keep_rule:CLAUDE.md:0'):
            with self.subTest(key=key), self.assertRaises(FactoryError) as e:
                wizard.run(
                    self.root,
                    out=self.lines.append,
                    answers=dict(FILE, project='existing', **{key: 'n'}),
                    env={},
                    file=True,
                )
            self.assertIn('"%s" must be typed by you' % key, str(e.exception))


class DoctorSaysAClashingSkill(unittest.TestCase):
    def test_a_skill_of_the_owners_with_a_kit_skills_name_is_a_problem_in_doctor(self):
        kit = Path(precheck.__file__).resolve().parent.parent.parent / 'skills' / 'flow'
        name = skillclash.read_text(next(kit.glob('*.md')).read_text())[0] or next(kit.glob('*.md')).stem
        home = Path(tempfile.mkdtemp())
        (home / '.claude' / 'skills' / name).mkdir(parents=True)
        (home / '.claude' / 'skills' / name / 'SKILL.md').write_text(
            '---\nname: %s\ndescription: mine\n---\nmine\n' % name
        )
        from fake import CFG

        lines = []
        with mock.patch.dict(os.environ, {'HOME': str(home)}):
            setup.doctor(dict(CFG), out=lines.append)
        self.assertTrue([x for x in lines if 'own skill' in x and name in x], lines)


class TheComputerCheckStopsSetUp(Setup):
    PROBLEM = (['PROBLEM (git): git is missing', '1 problem(s): fix each, then run this again.'], 1)

    def run_with(self, ask):
        with mock.patch.object(precheck, 'report', return_value=self.PROBLEM):
            return wizard.run(
                self.root, ask=ask, out=self.lines.append, answers=dict(FILE, project='existing'), file=True, env=None
            )

    def test_a_problem_the_check_counts_stops_with_its_sentences_and_nothing_is_written(self):
        with self.assertRaises(FactoryError) as e:
            self.run_with(lambda p: '')
        self.assertIn('PROBLEM (git): git is missing', str(e.exception))
        self.assertFalse((self.root / '.factory').exists())

    def test_no_terminal_is_a_stop_and_the_typed_words_go_on(self):
        def eof(_):
            raise EOFError

        with self.assertRaises(FactoryError):
            self.run_with(eof)
        asked = []
        self.run_with(
            lambda p: asked.append(p) or setupsays.GO_ON if 'anyway' in p else 'no' if 'When a change' in p else ''
        )
        self.assertTrue(asked)  # the owner was asked, and what was typed let set-up go on to its questions


if __name__ == '__main__':
    unittest.main()
