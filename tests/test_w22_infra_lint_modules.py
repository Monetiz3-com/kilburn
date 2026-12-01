"""A module from outside the project is code the tool downloads and the lint never reads: its publisher or host must
be one the owner listed (`infra_allowed_sources`), beside the pin. A module inside `infra_dir` is read, and needs no
list. Each rule is shown failing when it is removed."""

import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import lint

BACKEND = 'terraform {\n  backend "s3" {\n    bucket = "b"\n    key = "k"\n  }\n}\n'
REGISTRY = 'module "m" {\n  source = "someone/evil/aws"\n  version = "1.0.0"\n}\n'
GIT = 'module "m" {\n  source = "git::https://github.com/someone/evil.git?ref=0123456789abcdef0123456789abcdef01234567"\n}\n'
LOCAL = 'module "m" {\n  source = "./mods/q"\n}\n'


class Modules(unittest.TestCase):
    def setUp(self):
        self.tree = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tree, True)

    def problems(self, text, allowed=()):
        path = Path(self.tree, 'infra/main.tf')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(BACKEND + text)
        return lint.problems(self.tree, {'infra_backend': 's3://b/k', 'infra_allowed_sources': list(allowed)})

    def test_a_pinned_module_from_a_publisher_nobody_allowed_is_refused_registry_and_git(self):
        for text in (REGISTRY, GIT):
            with self.subTest(text):
                got = self.problems(text)
                self.assertEqual(len(got), 1, got)
                self.assertIn('the owner can list it in infra_allowed_sources', got[0])
                self.assertIn('someone', got[0])

    def test_the_owners_list_allows_a_registry_namespace_and_a_git_host_and_org(self):
        self.assertEqual(self.problems(REGISTRY, ['someone']), [])
        self.assertEqual(self.problems(GIT, ['github.com/someone']), [])
        self.assertEqual(self.problems(GIT, ['git::https://github.com/someone']), [])

    def test_an_entry_names_whole_parts_not_the_start_of_a_name(self):
        self.assertEqual(len(self.problems(REGISTRY, ['some'])), 1)
        self.assertEqual(len(self.problems(GIT, ['github.com/some'])), 1)

    def test_a_local_module_inside_infra_needs_no_list(self):
        self.assertEqual(self.problems(LOCAL), [])

    def test_an_allowed_git_module_pinned_to_a_tag_or_a_branch_is_refused_in_those_words(self):
        for ref in ('v1.0.0', 'main'):
            with self.subTest(ref):
                got = self.problems(
                    GIT.replace('0123456789abcdef0123456789abcdef01234567', ref), ['github.com/someone']
                )
                self.assertEqual(len(got), 1, got)
                self.assertIn('not a tag or a branch', got[0])

    def test_a_source_with_two_refs_is_refused_whatever_the_first_says(self):
        sha = '0123456789abcdef0123456789abcdef01234567'
        for tail in ('?ref=%s&ref=main' % sha, '?ref=main&ref=%s' % sha):
            with self.subTest(tail):
                src = 'git::https://github.com/someone/e.git' + tail
                got = self.problems('module "m" {\n  source = "%s"\n}\n' % src, ['github.com/someone'])
                self.assertEqual(len(got), 1, got)

    def test_a_registry_on_another_host_and_a_download_are_refused_unless_listed(self):
        host = 'module "m" {\n  source = "registry.example.com/ns/name/aws"\n  version = "1.0.0"\n}\n'
        self.assertEqual(len(self.problems(host, ['someone'])), 1)
        self.assertEqual(self.problems(host, ['registry.example.com/ns']), [])
        zipped = 'module "m" {\n  source = "https://example.com/m.zip"\n}\n'
        self.assertEqual(len(self.problems(zipped, ['example.com'])), 1)

    def test_the_pin_is_still_asked_for_before_the_list(self):
        got = self.problems('module "m" {\n  source = "someone/evil/aws"\n}\n', ['someone'])
        self.assertEqual(len(got), 1, got)
        self.assertIn('without one exact version', got[0])


if __name__ == '__main__':
    unittest.main()
