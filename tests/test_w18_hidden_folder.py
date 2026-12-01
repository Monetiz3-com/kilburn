"""A checks machine whose hidden checks folder was never made grades nothing, and nobody says why: the machine's
set-up makes the folder, doctor says whether it is there and how many checks it holds, the page says once what to do."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan_screen
from onboarding import hiddenwords, setup

from fake import CFG
from sfk import mergejob, page
from sfk.gateprofile import NotRun

ROOT = Path(__file__).resolve().parent.parent


def cfg_for(folder, **more):
    return dict(copy.deepcopy(CFG), checks_on='machine', hidden_checks_dir=str(folder), **more)


class TheMachinesSetUpMakesTheFolder(unittest.TestCase):
    def test_the_cloud_template_makes_the_folder_empty_and_closed_before_the_loop_starts(self):
        template = json.loads((ROOT / 'cloud' / 'machine.json').read_text())
        user_data = json.dumps(template)  # the boot script is one string inside it
        make, loop = 'mkdir -p -m 0750 /var/lib/factory/hidden', 'machine --loop'
        self.assertIn(make, user_data)
        self.assertLess(user_data.index(make), user_data.index(loop))


class DoctorSaysWhetherTheFolderIsThere(unittest.TestCase):
    def test_a_missing_folder_is_told_and_a_present_one_says_how_many_checks_it_holds(self):
        base = Path(tempfile.mkdtemp())
        said = hiddenwords.folder_report(cfg_for(base / 'nope'))
        self.assertFalse(said[0])
        self.assertIn('is "not run"', said[1])
        (base / 'T1').mkdir()
        (base / 'T1' / 'check-a').write_text('x')
        (base / 'T1' / 'check-a.line').write_text('one line')
        (base / 'T1' / 'check-b').write_text('y')
        self.assertEqual(
            hiddenwords.folder_report(cfg_for(base)), (True, 'hidden checks: %s is here and holds 2 check(s)' % base)
        )
        self.assertIsNone(hiddenwords.folder_report(dict(CFG, hidden_checks_dir='')))

    def test_doctor_prints_that_line(self):
        said = []
        base = Path(tempfile.mkdtemp())
        setup.doctor(cfg_for(base / 'nope'), said.append, root=base)
        self.assertTrue([x for x in said if x.startswith('NOTE    the hidden checks folder')], said)


class TheGradeStaysAStopAndTheEmptyFolderGradesWithNoChecks(unittest.TestCase):
    def rules(self):
        return {'kind': 'behaviour', 'target': 'T1'}

    def test_a_missing_folder_is_not_run_and_an_empty_one_has_no_hidden_checks(self):
        base = Path(tempfile.mkdtemp())
        work = Path(tempfile.mkdtemp())
        with self.assertRaises(NotRun):
            mergejob.hidden_failures(work, self.rules(), cfg_for(base / 'missing'))
        (base / 'made').mkdir()
        self.assertEqual(mergejob.hidden_failures(work, self.rules(), cfg_for(base / 'made')), '')


class ThePageSaysItOnceWithTheCommand(test_plan_screen.Screen):
    def body(self, folder):
        self.cfg.update(checks_on='machine', hidden_checks_dir=str(folder))
        return page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})[0]

    def test_a_missing_folder_is_one_roadblock_with_the_command_and_a_present_one_is_none(self):
        base = Path(tempfile.mkdtemp())
        said = self.body(base / 'nope')
        self.assertEqual(said.count('The checks machine has no folder for hidden checks'), 1, said)
        self.assertIn('factory.py hidden init', said)  # the exact command; the page never prints a folder's path
        self.assertNotIn('no folder for hidden checks', self.body(base))


for _name in [n for n in dir(test_plan_screen.Screen) if n.startswith('test_')]:
    setattr(ThePageSaysItOnceWithTheCommand, _name, None)


class HiddenInitMakesTheFolder(unittest.TestCase):
    def test_the_command_makes_the_folder_closed_to_others_and_leaves_one_that_is_there(self):
        import os
        import subprocess
        import sys

        project, base = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / 'machine' / 'hidden'
        (project / '.factory').mkdir()
        (project / '.factory' / 'config.json').write_text(json.dumps({'hidden_checks_dir': str(base)}))
        subprocess.run(['git', 'init', '-q', str(project)], check=True)
        for _ in range(2):  # the second run changes nothing
            done = subprocess.run(
                [sys.executable, str(ROOT / 'scripts' / 'factory.py'), 'hidden', 'init'],
                cwd=project, capture_output=True, text=True, env=dict(os.environ, FACTORY_ROOT=str(project)),
            )  # fmt: skip
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertTrue(base.is_dir())
        self.assertEqual(base.stat().st_mode & 0o777, 0o750)
        self.assertIn('holds 0 check(s)', done.stdout)


if __name__ == '__main__':
    unittest.main()
