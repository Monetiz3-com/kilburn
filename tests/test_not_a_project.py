"""`doctor`, `status` and `map` run in the home folder or in a folder that holds repositories say "this is not a
project", not only that there are no settings. Through the command line."""

import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory


class NotAProject(unittest.TestCase):
    def run_it(self, root, home, *argv):
        err, out = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root), 'HOME': str(home)}),
            contextlib.redirect_stderr(err),
            contextlib.redirect_stdout(out),
        ):
            factory.main(list(argv))
        return err.getvalue() + out.getvalue()

    def test_home_and_a_folder_of_repositories_say_so_and_a_project_without_settings_keeps_its_words(self):
        top = Path(tempfile.mkdtemp()).resolve()
        home, parent, lone = top / 'home', top / 'parent', top / 'lone'
        for d in (home, parent / 'one', lone):
            d.mkdir(parents=True)
        subprocess.run(['git', 'init', '-q', str(parent / 'one')], check=True)
        subprocess.run(['git', 'init', '-q', str(lone)], check=True)
        for argv in (('doctor',), ('status',), ('map', 'show')):
            for folder, why in ((home, 'your home folder'), (parent, 'a folder that holds other repositories')):
                with self.subTest(argv, folder=folder.name):
                    said = self.run_it(folder, home, *argv)
                    self.assertRegex(said, 'not a project')
                    if argv[0] != 'map':
                        self.assertIn('This is not a project: it is ' + why, said)
            if argv[0] != 'map':
                self.assertIn('There are no settings in this folder yet', self.run_it(lone, home, *argv))

    def test_map_in_a_sub_folder_of_a_repository_and_in_the_kits_own_folder_says_so(self):
        top = Path(tempfile.mkdtemp()).resolve()
        (top / 'sub').mkdir(parents=True)
        subprocess.run(['git', 'init', '-q', str(top)], check=True)
        kit = Path(__file__).resolve().parent.parent
        for folder, why in ((top / 'sub', 'inside a repository, below its top'), (kit, "the kit's own folder")):
            with self.subTest(why):
                said = self.run_it(folder, top / 'elsewhere', 'map', 'show')
                self.assertIn('This is not a project: it is ' + why, said)


if __name__ == '__main__':
    unittest.main()
