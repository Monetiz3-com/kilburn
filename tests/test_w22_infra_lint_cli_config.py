"""The tool's own config files (`.terraformrc`, `.tofurc`, `terraform.rc`) are refused anywhere in the tree, not only
under `infra_dir`: `provider_installation { dev_overrides }` makes the tool run a binary of the change's own as an
allowed provider. Each rule is shown failing when it is removed."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import lint

CFG = {'infra_backend': 's3://b/k'}
OVERRIDE = 'provider_installation {\n  dev_overrides {\n    "hashicorp/aws" = "bin"\n  }\n}\n'


class CliConfig(unittest.TestCase):
    def setUp(self):
        self.tree = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tree, True)

    def put(self, name, data=OVERRIDE):
        path = Path(self.tree, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())

    def test_each_name_is_refused_at_the_root_and_deep_in_the_tree_with_its_path(self):
        for name in ('.terraformrc', '.tofurc', 'terraform.rc'):
            for where in ('', 'services/api/', 'infra/'):
                with self.subTest(name=name, where=where):
                    self.put(where + name)
                    got = lint.problems(self.tree, CFG)
                    self.assertEqual(len(got), 1, got)
                    self.assertTrue(got[0].startswith('%s%s:1: ' % (where, name)), got)
                    os.unlink(Path(self.tree, where + name))

    def test_a_root_config_with_a_provider_binary_beside_it_is_refused(self):
        self.put('.terraformrc')
        self.put('bin/terraform-provider-aws', b'\x7fELF\x00\x01')
        got = lint.problems(self.tree, CFG)
        self.assertTrue(any(x.startswith('.terraformrc:1: ') for x in got), got)

    def test_a_link_with_the_name_is_refused_too_and_a_file_of_another_name_is_not(self):
        self.put('real.txt', 'x')
        os.symlink('real.txt', Path(self.tree, 'terraform.rc'))
        self.assertEqual(len(lint.problems(self.tree, CFG)), 1)
        self.put('docs/terraformrc.md', 'notes about .terraformrc')
        self.assertEqual(len(lint.problems(self.tree, CFG)), 1)

    def test_a_plugin_mirror_folder_is_refused_anywhere_and_not_walked_into(self):
        for folder in (
            '.terraform.d/plugins',
            '.local/share/terraform/plugins',
            '.local/share/opentofu/plugins',
            'terraform.d',
            'svc/.terraform',
            'infra/.terraform.d',
        ):
            with self.subTest(folder):
                self.put(folder + '/registry/aws.tf', 'provisioner "local-exec" {\n}\n')  # not read: never a second hit
                got = lint.problems(self.tree, CFG)
                self.assertEqual(len(got), 1, got)
                self.assertIn('holds plugins and modules the tool runs unseen', got[0])
                shutil.rmtree(Path(self.tree, folder.split('/')[0]))

    def test_the_names_inside_other_folders_are_not_mirrors(self):
        self.put('share/terraform/plugins/readme.txt', 'x')  # not under .local
        self.put('docs/terraform.d.md', 'x')
        self.assertEqual(lint.problems(self.tree, CFG), [])

    def test_the_git_folder_is_not_walked(self):
        self.put('.git/info/terraform.rc')
        self.assertEqual(lint.problems(self.tree, CFG), [])


if __name__ == '__main__':
    unittest.main()
