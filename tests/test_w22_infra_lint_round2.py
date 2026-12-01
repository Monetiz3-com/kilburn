"""The second round of the infrastructure lint (scripts/infra/lint.py): the one-line provider form passes, every
offending provider is named, a provider the owner did not allow is refused, and a plugin folder or a binary under
`infra_dir` is refused. Each rule is shown failing when it is removed."""

import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import lint

CFG = {'infra_backend': 's3://b/k', 'infra_allowed_sources': ['acme/extra']}
ONE = 'terraform {\n  required_providers {\n    %s\n  }\n  backend "s3" {\n    bucket = "b"\n    key = "k"\n  }\n}\n'


class Round2(unittest.TestCase):
    def setUp(self):
        self.tree = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tree, True)

    def put(self, text, name='infra/main.tf', binary=False):
        path = Path(self.tree, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if binary else text.encode())

    def problems(self, providers, cfg=CFG):
        self.put(ONE % providers)
        return lint.problems(self.tree, cfg)

    def test_the_one_line_provider_form_passes(self):
        self.assertEqual(self.problems('aws = { source = "hashicorp/aws", version = "5.0.0" }'), [])

    def test_the_one_line_form_without_an_exact_version_is_still_refused(self):
        got = self.problems('aws = { source = "hashicorp/aws", version = "~> 5.0" }')
        self.assertEqual(len(got), 1, got)
        self.assertIn('no one exact version', got[0])

    def test_every_offending_provider_is_named_not_only_the_first(self):
        got = self.problems(
            'aws = { source = "hashicorp/aws", version = "~> 5.0" }\n'
            '    cloudflare = { source = "cloudflare/cloudflare", version = "~> 4" }'
        )
        self.assertEqual(len(got), 2, got)
        self.assertTrue(any('provider aws ' in x for x in got), got)
        self.assertTrue(any('provider cloudflare ' in x for x in got), got)

    def test_a_provider_the_owner_did_not_allow_is_refused_with_the_setting_named(self):
        got = self.problems('evil = { source = "someone/evil", version = "1.0.0" }')
        self.assertEqual(len(got), 1, got)
        self.assertIn('someone/evil', got[0])
        self.assertIn('infra_allowed_sources', got[0])

    def test_with_no_list_the_two_built_in_names_pass_and_any_other_is_refused(self):
        bare = {'infra_backend': 's3://b/k'}
        self.assertEqual(self.problems('aws = { source = "hashicorp/aws", version = "5.0.0" }', bare), [])
        self.assertEqual(
            self.problems('c = { source = "registry.opentofu.org/cloudflare/cloudflare", version = "4.0.0" }', bare), []
        )
        self.assertEqual(len(self.problems('x = { source = "acme/extra", version = "1.0.0" }', bare)), 1)

    def test_the_owners_list_adds_a_provider(self):
        self.assertEqual(self.problems('x = { source = "acme/extra", version = "1.0.0" }'), [])

    def test_the_registry_host_in_a_source_does_not_hide_a_provider(self):
        self.assertEqual(
            self.problems('aws = { source = "registry.terraform.io/hashicorp/aws", version = "5.0.0" }'), []
        )
        got = self.problems('x = { source = "registry.terraform.io/someone/x", version = "5.0.0" }')
        self.assertEqual(len(got), 1, got)

    def test_a_plugin_folder_is_refused_and_not_walked_into(self):
        for name in ('terraform.d', '.terraform'):
            with self.subTest(name):
                self.put('x', 'infra/%s/plugins/p' % name)
                got = lint.problems(self.tree, CFG)
                self.assertEqual(len(got), 1, got)
                self.assertRegex(got[0], r'^infra/%s:1: ' % name.replace('.', r'\.'))
                shutil.rmtree(Path(self.tree, 'infra', name))

    def test_a_binary_file_is_refused_whatever_its_name(self):
        for name in ('infra/plugin', 'infra/main.tf', 'infra/mods/a.bin'):
            with self.subTest(name):
                self.put(b'\x7fELF\x00\x01', name, binary=True)
                got = lint.problems(self.tree, CFG)
                self.assertTrue(any('a binary file' in x for x in got), got)
                Path(self.tree, name).unlink()


if __name__ == '__main__':
    unittest.main()
