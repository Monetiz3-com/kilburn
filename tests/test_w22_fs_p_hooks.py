"""The three lines the chat side needs inside onboarding: absolute kit path in what install writes, a clash of the
user's own skills said as a problem by install and doctor, and the tool check said first on the answers route."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import install, wizard
from test_wizard import ANSWERS, setUpModule, tearDownModule  # noqa: F401  (the answers, and the set-up and tear-down)

from helpers import repo_with_origin, sh


class Scratch(unittest.TestCase):
    def setUp(self):
        self.root, self.home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        sh('git', 'init', '-q', str(self.root))
        patcher = mock.patch.dict(os.environ, {'HOME': str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_install(self):
        said = []
        install.install(self.root, {}, 'claude-code', out=said.append)
        return said


class TheKitsAbsolutePath(Scratch):
    def test_installed_skills_and_the_map_hold_a_pointer_and_never_the_variable_or_a_path(self):
        self.run_install()
        texts = [p.read_text() for p in install.target(self.root, {}, 'claude-code')[0].glob('*/SKILL.md')]
        texts.append((self.root / 'CLAUDE.md').read_text())
        self.assertGreater(len(texts), 8)
        for text in texts:
            self.assertNotIn('$KIT', text)
            self.assertNotIn(str(install.KIT.resolve()), text)  # the path is in one file git does not take
        self.assertIn(install.RUN, ''.join(texts))
        self.assertEqual((self.root / '.factory' / 'kit').read_text(), str(install.KIT.resolve()) + '\n')
        self.assertTrue((install.KIT / 'scripts' / 'factory.py').is_file())

    def test_a_second_install_finds_its_own_skills_current(self):
        self.run_install()
        self.assertEqual(set(install.states(self.root, {}, 'claude-code').values()), {'current'})


class AClashOfTheUsersOwnSkills(Scratch):
    def clash(self):
        self.name = next(iter(install.kit_skills()))
        mine = self.home / '.claude' / 'skills' / self.name
        mine.mkdir(parents=True)
        (mine / 'SKILL.md').write_text('---\nname: %s\ndescription: my own steps\n---\nMine.\n' % self.name)

    def test_install_and_doctor_say_it_as_a_problem_and_doctor_does_not_say_ok(self):
        self.clash()
        said = self.run_install()
        self.assertTrue([x for x in said if x.startswith('PROBLEM') and 'named ' + self.name in x], said)
        lines = []
        self.assertGreaterEqual(install.doctor(self.root, {}, out=lines.append), 1)
        self.assertTrue([x for x in lines if x.startswith('PROBLEM') and 'named ' + self.name in x], lines)
        self.assertFalse([x for x in lines if x.startswith('ok') and 'claude-code' in x], lines)

    def test_with_no_clash_doctor_says_ok(self):
        self.run_install()
        lines = []
        self.assertEqual(install.doctor(self.root, {}, out=lines.append), 0)
        self.assertTrue([x for x in lines if x.startswith('ok') and 'claude-code' in x], lines)


class TheToolCheckComesFirst(unittest.TestCase):
    def test_the_answers_route_says_a_missing_tool_before_the_interview(self):
        tmp, root = repo_with_origin()
        said = []
        report = (['PROBLEM (missing): gh is not installed.'], 1)
        with (
            mock.patch('chatstart.precheck.report', return_value=report) as r,
            mock.patch.object(wizard.setup, 'doctor', return_value=0),
        ):
            try:
                wizard.run(root, ask=lambda _: '', out=said.append, answers=dict(ANSWERS, project='existing'))
            except Exception:  # what follows is the real set-up with this computer's own tools: only the order counts
                pass
        r.assert_called_once()
        self.assertEqual(r.call_args[0][1], dict(os.environ))
        self.assertIn(report[0][0], said[:3])  # said right after the folder's own lines, before the interview


class TheToolsSentenceIsTrueForEachPair(unittest.TestCase):
    def test_one_family_on_both_sides_never_says_neither_judges_its_own_work(self):
        from onboarding import firstrun

        fam = {'claude': ['sh'], 'gpt': ['sh']}
        same = firstrun.tools_sentence('claude', 'claude', fam)
        self.assertNotIn('neither judges its own work', same)
        self.assertIn('judges its own work', same)
        two = firstrun.tools_sentence('claude', 'gpt', fam)
        self.assertIn('neither judges its own work', two)


if __name__ == '__main__':
    unittest.main()
