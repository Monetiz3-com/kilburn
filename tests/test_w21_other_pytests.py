"""The isolated judge on older pytests, each in a throwaway virtual environment made from the package index (a version
that cannot be installed here, or does not run on this Python, is said to be skipped, not passed over): the honest
build lands, and the plants that matter most (a conftest at the root, the settings files, a module named like the
runner's own) are never what decides. The judge's profile says which versions it has been shown on."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from test_w21_real_runners import PLANTS, RIGHT, TEST, WRONG, make_venv, project, real_path

PROFILES = Path(__file__).resolve().parent.parent / 'profiles'
VERSIONS = ('7.0.1', '8.2.0')  # the oldest 7 that installs on a current Python, and a recent 8; 9 is the default's
BITE = ('conftest', 'conftest that ends the process', 'pytest.ini', 'tox.ini', 'pyproject.toml')  # fool a bare pytest
SHOWN = ('conftest', 'pytest.ini', 'pyproject.toml', 'the runner itself', 'a package file above the test')


@slow
class OlderPytests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def image(self, version):
        folder, scratch = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, folder, True)
        self.addCleanup(__import__('shutil').rmtree, scratch, True)
        # pip, on an older Python, unpacks the certificate bundle into the temporary folder and removes it as it ends:
        # a folder of its own, removed here, leaves nothing in the run's temporary folder however the child ends
        env = dict(os.environ, TMPDIR=scratch)
        make_venv(folder, with_pip=True, env=env)
        got = subprocess.run(
            [folder + '/bin/python', '-m', 'pip', 'install', '-q', 'pytest==' + version],
            capture_output=True,
            text=True,
            env=env,
        )
        said = subprocess.run(
            [folder + '/bin/python', '-m', 'pytest', '--version'], capture_output=True, text=True, env=env
        )
        if got.returncode or said.returncode:
            return None, (got.stderr or said.stderr).strip().splitlines()[-1:] or ['no reason given']
        return folder, ''

    def bare(self, files):
        """pytest alone on a wrong product with the plant beside it: no grade, no judge."""
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in dict({'src/greet.py': WRONG, 'tests/acceptance/T5/test_a.py': TEST}, **files).items():
                (Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / name).write_text(text)
            return subprocess.run(
                ['python3', '-m', 'pytest', '-q', 'tests/acceptance/T5/test_a.py'], cwd=tmp, capture_output=True
            )

    def images(self):
        """[(name, venv folder or None, why not)]: the environments named in FACTORY_PYTEST_VENVS (folders, colon
        separated: a machine that cannot reach the index brings its own), then one made from the index per version."""
        named = [x for x in os.environ.get('FACTORY_PYTEST_VENVS', '').split(':') if x]
        return [(x, x, '') for x in named] + [(v,) + self.image(v) for v in VERSIONS if not named]

    def test_the_judge_on_each_older_pytest(self):
        for version, folder, why in self.images():
            with self.subTest(version):
                if folder is None:
                    self.skipTest('pytest %s cannot be installed or run here: %s' % (version, why))
                mock.patch.dict(os.environ, {'PATH': folder + '/bin:' + real_path()}).start()
                for name in BITE:  # the control: a plant that does not fool the bare runner here proves nothing below
                    self.assertEqual(
                        self.bare(dict(PLANTS[name])).returncode, 0, '%s: %s does not bite' % (version, name)
                    )
                honest = project('python-pytest', ['**'])
                honest.pr('T5', {'src/greet.py': RIGHT})
                self.assertIn('merged', honest.run()[0][0])
                for name in SHOWN:
                    p = project('python-pytest', ['**'])
                    p.pr('T5', dict(PLANTS[name], **{'src/greet.py': WRONG}))
                    self.assertNotIn('merged', p.run()[0][0], name)

    def test_the_profile_says_which_pytests_it_has_been_shown_on(self):
        about = json.loads((PROFILES / 'python-pytest.json').read_text())['about']
        for version in ('7.0.1', '8.2.0', '9.1.1'):
            self.assertIn(version, about)
        self.assertTrue(sys.version_info >= (3, 9))


if __name__ == '__main__':
    unittest.main()
