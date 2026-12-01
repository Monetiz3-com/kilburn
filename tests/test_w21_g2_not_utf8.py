"""A document that is not UTF-8 text (a README or a functional specification saved as Latin-1) ends a command in one
line that names the file and says what to do, never in a traceback. Real commands, run as a person runs them."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk.common import refusal

FACTORY = str(Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py')
LATIN_1 = b'caf\xe9 au lait\n'


class NotUtf8(unittest.TestCase):
    def project(self, bad=None):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(str(root), True))
        files = {
            'README.md': b'# Readme\n',
            'docs/plan/requirement.md': b'# Requirement\nR-1 a thing\n',
            'docs/program/PRD.md': b'R-1 a thing\n',
            'docs/plan/wave-1.json': b'{"wave": 1, "requirements": ["R-1"], "tasks": []}',
            'docs/plan/trace.json': b'{}',
        }
        if bad:
            files[bad] = LATIN_1
        for name, data in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(data)
        subprocess.run(['git', 'init', '-q'], cwd=str(root), check=True)
        return root

    def run_factory(self, root, *args):
        env = dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null')
        return subprocess.run(
            [sys.executable, FACTORY] + list(args), cwd=str(root), capture_output=True, text=True, env=env
        )

    def test_plan_check_names_each_document_it_cannot_read(self):
        for name in (
            'README.md',
            'docs/plan/requirement.md',
            'docs/program/PRD.md',
            'docs/plan/wave-1.json',
            'docs/plan/trace.json',
        ):
            with self.subTest(name):
                r = self.run_factory(self.project(name), 'plan', 'check')
                self.assertNotIn('Traceback', r.stderr)
                self.assertEqual(r.returncode, 1, r.stderr)  # as for any refusal
                self.assertIn('refused: %s is not UTF-8 text: save it as UTF-8' % name, r.stderr)

    def test_plan_ids_names_a_functional_specification_it_cannot_read(self):
        root = self.project()
        spec = root.parent / ('spec-%s.md' % root.name)
        spec.write_bytes(b'# Spec\n\nThe system shall serve ' + LATIN_1)
        self.addCleanup(lambda: spec.unlink())
        r = self.run_factory(root, 'plan', 'ids', str(spec))
        self.assertNotIn('Traceback', r.stderr)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn('is not UTF-8 text: save it as UTF-8', r.stderr)
        self.assertIn(spec.name, r.stderr)

    def test_a_file_that_is_missing_is_still_said_as_before_and_a_good_one_is_not_refused(self):
        r = self.run_factory(self.project(), 'plan', 'check')
        self.assertNotIn('UTF-8', r.stderr + r.stdout)
        self.assertEqual(
            refusal(FileNotFoundError(2, 'No such file or directory', 'x.md')),
            'No such file or directory: x.md',
        )


if __name__ == '__main__':
    unittest.main()
