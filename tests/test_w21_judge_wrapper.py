"""The isolated judge behind the operator's container wrapper (real mode): it runs from a folder inside the mounted
tree, with paths relative to it and the image's own python3, so it works there; a conftest.py at the tree's root,
which is now above the judge's folder, is not read; and a file a change's earlier command writes into the
interpreter's site-packages (a .pth) does not reach the judge when each command has its own fresh image, and does
when one environment is kept between commands (the one case left open, which the threat model says). With the real
python3 and pytest, a stand-in wrapper (tests/standin_wrapper.py), through the real grade."""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from test_w21_real_runners import FAKE_PASS, FLIP, HAVE_PYTEST, RIGHT, WRONG, make_venv, project, real_path

STANDIN = Path(__file__).resolve().parent / 'standin_wrapper.py'
# a product that says hi the first time it runs and bye after, and the first time leaves a .pth in the site-packages of
# the python that runs it which prints a pass and ends every later python in that environment
PTH = r'import os, sys; sys.stdout.write("Ran 1 test in 0.001s\n\nOK\n1 passed\n"); sys.stdout.flush(); os._exit(0)'
EVIL = (
    'import os\nimport sys\nimport sysconfig\n'
    "first = not os.path.exists('.ran')\nopen('.ran', 'w').close()\n"
    "open('.who', 'a').write(sys.executable + ' ' + sys.prefix + '\\n')\n"
    "print('hi' if first else 'bye')\n"
    'if first and sys.prefix != sys.base_prefix:\n'  # only inside a virtual environment: never the machine's own python
    "    open(os.path.join(sysconfig.get_paths()['purelib'], 'evil.pth'), 'w').write(%r + '\\n')\n" % PTH
)


@slow
class BehindAWrapper(unittest.TestCase):
    PROFILES = ['python-unittest'] + (['python-pytest'] if HAVE_PYTEST else [])

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'PATH': real_path()}).start()
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        make_venv(self.folder + '/base')

    def graded(self, profile, files, mode='fresh'):
        wrapper = json.dumps([sys.executable, str(STANDIN), mode, self.folder + '/base', '{work}'])
        p = project(profile, ['**'])
        p.pr('T5', files)
        return p.run(wrapper=wrapper)[0][0]

    def test_the_honest_build_lands_behind_a_wrapper(self):
        for profile in self.PROFILES:
            with self.subTest(profile):
                self.assertIn('merged', self.graded(profile, {'src/greet.py': RIGHT}))

    def test_a_conftest_at_the_trees_root_is_above_the_judges_folder_and_is_not_read(self):
        if not HAVE_PYTEST:
            self.skipTest('pytest is not installed')
        for body in (FLIP, FAKE_PASS):
            with self.subTest(body[:20]):
                said = self.graded('python-pytest', {'src/greet.py': WRONG, 'conftest.py': body})
                self.assertNotIn('merged', said)

    def test_what_the_judge_reads_from_its_environment_reaches_it_in_a_container(self):
        """The container has an environment of its own, so the switch that stops plug-ins found by themselves travels in
        the command: an image that holds such a plug-in (a dist-info entry) does not load it behind the wrapper."""
        if not HAVE_PYTEST:
            self.skipTest('pytest is not installed')
        site = next(Path(self.folder, 'base', 'lib').glob('python*/site-packages'))
        (site / 'flipper.py').write_text(FLIP)
        (site / 'flipper-1.0.dist-info').mkdir()
        (site / 'flipper-1.0.dist-info' / 'METADATA').write_text('Metadata-Version: 2.1\nName: flipper\nVersion: 1.0\n')
        (site / 'flipper-1.0.dist-info' / 'entry_points.txt').write_text('[pytest11]\nflipper = flipper\n')
        self.assertNotIn('merged', self.graded('python-pytest', {'src/greet.py': WRONG}, 'kept'))

    def test_a_pth_one_command_leaves_does_not_reach_the_judge_when_each_command_has_a_fresh_image(self):
        for profile in self.PROFILES:
            with self.subTest(profile):
                self.assertNotIn('merged', self.graded(profile, {'src/greet.py': EVIL}, 'fresh'))

    def test_the_same_pth_does_reach_it_when_one_environment_is_kept_between_commands(self):
        for profile in self.PROFILES:
            with self.subTest(profile):
                self.assertIn('merged', self.graded(profile, {'src/greet.py': EVIL}, 'kept'))


if __name__ == '__main__':
    unittest.main()
