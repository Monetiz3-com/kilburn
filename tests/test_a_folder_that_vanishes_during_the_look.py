"""A folder removed while set-up reads the project (by a build, by an editor) is skipped; set-up does not end in a
trace. Through the walk that finds the project's builds (`wizard.scan_builds`, which `wizard.unlisted_builds` calls)."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard


class TheWalkSkipsWhatIsGone(unittest.TestCase):
    def project(self):
        root = Path(tempfile.mkdtemp())
        for name in ('a', 'b'):
            (root / name / 'inner').mkdir(parents=True)
            (root / name / 'package.json').write_text('{"scripts": {"test": "true"}}')
        (root / 'package.json').write_text('{"scripts": {"test": "true"}}')
        return root

    def test_a_folder_gone_when_the_walk_reaches_it_is_skipped_and_the_rest_is_read(self):
        root = self.project()
        real = wizard.build_tool

        def vanishing(d, base):
            if Path(d).name == 'a':  # removed between the listing and the read
                shutil.rmtree(d)
            return real(d, base)

        with mock.patch.object(wizard, 'build_tool', vanishing):
            found, unlisted = wizard.scan_builds(root)
        self.assertTrue(found)  # the folders that are still there were read
        self.assertEqual([g['name'] for g in found if g['name'] == 'npm-a'], [])
        self.assertFalse((root / 'a').exists())

    def test_a_folder_removed_before_its_listing_is_read_is_skipped_too(self):
        root = self.project()
        real_iterdir = Path.iterdir

        def listing(self_):
            if self_.name == 'b':
                shutil.rmtree(self_)
            return real_iterdir(self_)

        with mock.patch.object(Path, 'iterdir', listing):
            wizard.scan_builds(root)  # raised FileNotFoundError before
        self.assertFalse((root / 'b').exists())


if __name__ == '__main__':
    unittest.main()
