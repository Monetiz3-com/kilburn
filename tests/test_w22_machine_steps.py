"""`factory doctor` on the checks machine says each step the start-up script does that this machine lacks, and
the same refusal of a wide wrapper the pass gives. Real path: `setup.mode_lines` with a stand-in container tool on the
path and a stand-in wrapper; the container tool and the reports are constructed, not a real container run."""

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import probe_standin as stand
from infra import steps
from onboarding import setup

from repo_helpers import Project
from sfk import mergejob

KIT = Path(__file__).resolve().parent.parent


def tool_folder(inspect_ok=True):
    """A folder with a stand-in `docker` that answers `image inspect` as given, for the path."""
    folder = Path(tempfile.mkdtemp(prefix='tool-'))
    tool = folder / 'docker'
    tool.write_text('#!/bin/sh\n[ "$1 $2" = "image inspect" ] && exit %d\nexit 0\n' % (0 if inspect_ok else 1))
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    return str(folder)


class TheMachineSaysWhatItLacks(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mergejob.WRAPPER_ASKED.clear()
        self.p = Project({'test_cmd': 'true', 'mode': 'real', 'checks_on': 'machine'})
        self.wrapper = ['wrapper', 'img@sha256:' + 'a' * 64]

    def lacks(self, env, path, wrapper=None):
        with mock.patch('infra.steps.shutil.which', lambda name: os.path.join(path, name) if path else None):
            return steps.missing(env, self.p.root, wrapper or self.wrapper)

    def test_each_missing_step_has_its_own_sentence(self):
        none = self.lacks({}, '')
        text = ' '.join(none)
        self.assertIn('no container tool', text)
        self.assertIn('landing token is not in', text)
        folder = tool_folder(inspect_ok=False)
        with mock.patch.dict(os.environ, {'PATH': folder + os.pathsep + os.environ['PATH']}):
            self.assertIn('image the container wrapper runs is not on this machine', ' '.join(self.lacks({}, folder)))
        folder = tool_folder()
        with mock.patch.dict(os.environ, {'PATH': folder + os.pathsep + os.environ['PATH']}):
            self.assertEqual(
                [s for s in self.lacks({'GH_TOKEN': 'x'}, folder) if 'image' in s or 'container tool' in s], []
            )

    def test_a_kit_on_a_branch_is_said_and_a_pinned_one_is_not(self):
        folder = tool_folder()
        env = {'GH_TOKEN': 'x'}
        with mock.patch.dict(os.environ, {'PATH': folder + os.pathsep + os.environ['PATH']}):
            self.assertTrue(any('follows a branch' in s for s in self.lacks(env, folder)))
            from helpers import sh

            sh('git', '-C', str(self.p.root), 'checkout', '-q', '--detach')
            self.assertEqual(self.lacks(env, folder), [])

    def doctor_says(self, report, env):
        wrapper, _ = stand.make(report)
        lines = []
        cfg = dict(self.p.cfg(), mode='real', sandbox={'runtime': 'docker', 'image': 'x'})
        with mock.patch.dict(os.environ, dict(env, FACTORY_GRADE_WRAPPER=wrapper)):
            code = setup.mode_lines(cfg, lines.append)
        return code, ' '.join(lines)

    def test_doctor_refuses_a_wide_wrapper_and_names_the_missing_steps_of_a_narrow_one(self):
        wide = stand.with_lines(stand.NARROW, **{'status Uid': 'status Uid:\t0\t0\t0\t0'})
        code, said = self.doctor_says(wide, {})
        self.assertEqual(code, 1)
        self.assertIn('it runs as root', said)
        mergejob.WRAPPER_ASKED.clear()
        code, said = self.doctor_says(stand.NARROW, {'GH_TOKEN': '', 'GITHUB_TOKEN': ''})
        self.assertEqual(code, 1)
        self.assertNotIn('wider than it should be', said)
        self.assertIn('landing token is not in', said)


class TheDocumentedWrapper(unittest.TestCase):
    """The wrapper line in docs/MACHINE.md is the one the template sets, and the kit's own text lint accepts it."""

    def line(self):
        text = (KIT / 'docs' / 'MACHINE.md').read_text()
        block = text.split('which passes the check above:', 1)[1].split('```')[1]
        return block.strip().replace('<ContainerImage>', 'img@sha256:' + 'a' * 64)

    def test_the_line_is_the_templates_and_has_no_problem_in_the_text_lint(self):
        from reporting import gitfolder

        template = json.loads((KIT / 'cloud' / 'machine.json').read_text())
        script = template['Resources']['Machine']['Properties']['UserData']['Fn::Base64']['Fn::Sub']
        wrapper = next(w for w in script.splitlines() if 'FACTORY_GRADE_WRAPPER=' in w).split("='", 1)[1][:-1]
        self.assertEqual(wrapper.replace('${ContainerImage}', 'img@sha256:' + 'a' * 64), self.line())
        self.assertFalse([x for x in gitfolder.wrapper_lines(self.line(), '/nowhere') if x.startswith('PROBLEM')])

    def test_the_line_passes_the_probe_decision_with_its_work_mount_only(self):
        wrapper = json.loads(self.line())
        self.assertEqual(wrapper.count('-v'), 1)
        self.assertEqual(wrapper[wrapper.index('-v') + 1], '{work}:/work')
        for flag in ('--network', '--cap-drop', '--read-only', '--user'):
            self.assertIn(flag, wrapper)


if __name__ == '__main__':
    unittest.main()
