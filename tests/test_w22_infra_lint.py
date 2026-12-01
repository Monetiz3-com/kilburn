"""The lint before any plan (scripts/infra/lint.py): what a plan or an apply must never run or fetch is refused with the
file, the line and the plain reason, and a clean change passes. Pure over the files of `infra_dir`; each banned form has
its own test, and each rule is shown failing when it is removed."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import lint

CFG = {'infra_backend': 's3://state-bucket/prod.tfstate', 'infra_allowed_sources': ['acme', 'example.com']}
CLEAN = """terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.31.0"
    }
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "= 4.20.0"
    }
  }
  backend "s3" {
    bucket = "state-bucket"
    key    = "prod.tfstate"
  }
}

module "dns" {
  source  = "acme/dns/aws"
  version = "1.2.3"
}

module "local" {
  source = "./modules/queue"
}

module "pinned" {
  source = "git::https://example.com/org/mod.git?ref=0123456789abcdef0123456789abcdef01234567"
}

data "aws_caller_identity" "me" {}

# provisioner "local-exec" in a comment is not a provisioner
resource "aws_s3_bucket" "b" {
  bucket = "a//b"
}
"""


class Lint(unittest.TestCase):
    def setUp(self):
        self.tree = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tree, True)

    def put(self, text, name='infra/main.tf'):
        path = Path(self.tree, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def problems(self, text, cfg=CFG):
        self.put(text)
        return lint.problems(self.tree, cfg)

    def test_a_clean_change_passes(self):
        self.assertEqual(self.problems(CLEAN), [])

    def test_a_problem_names_the_file_the_line_and_the_reason_and_the_list_is_sorted(self):
        self.put('\n\nresource "x" "y" {\n  provisioner "local-exec" {\n    command = "id"\n  }\n}\n', 'infra/b.tf')
        self.put('data "http" "z" {\n  url = "https://example.com"\n}\n', 'infra/a.tf')
        got = lint.problems(self.tree, CFG)
        self.assertEqual([x.split(':')[0] for x in got], ['infra/a.tf', 'infra/b.tf'])
        self.assertRegex(got[0], r'^infra/a\.tf:1: the data source http ')
        self.assertRegex(got[1], r'^infra/b\.tf:4: the provisioner local-exec ')

    def test_local_exec_and_remote_exec_are_refused(self):
        for kind in ('local-exec', 'remote-exec'):
            with self.subTest(kind):
                got = self.problems('resource "a" "b" {\n  provisioner "%s" {\n    x = 1\n  }\n}\n' % kind)
                self.assertEqual(len(got), 1, got)
                self.assertIn(kind, got[0])

    def test_the_external_and_http_data_sources_are_refused_and_an_ordinary_one_is_not(self):
        for kind in ('external', 'http'):
            with self.subTest(kind):
                self.assertEqual(len(self.problems('data "%s" "x" {\n}\n' % kind)), 1)
        self.assertEqual(self.problems('data "aws_vpc" "x" {\n}\n'), [])

    def test_a_provider_not_pinned_to_one_exact_version_is_refused(self):
        for version in ('~> 5.0', '>= 5.0.0', '5', 'latest', ''):
            with self.subTest(version):
                pin = '      version = "%s"\n' % version if version else ''
                head = 'terraform {\n  required_providers {\n    aws = {\n      source = "hashicorp/aws"\n'
                text = head + '%s    }\n  }\n}\n'
                got = self.problems(text % pin)
                self.assertEqual(len(got), 1, got)
                self.assertIn('the provider aws has no one exact version', got[0])

    def test_a_registry_module_needs_one_exact_version(self):
        for body in ('', '  version = "~> 1.0"\n', '  version = "latest"\n'):
            with self.subTest(body):
                got = self.problems('module "m" {\n  source = "acme/dns/aws"\n%s}\n' % body)
                self.assertEqual(len(got), 1, got)
                self.assertIn('a source without one exact version', got[0])

    def test_a_git_module_needs_a_full_commit_id_and_not_a_tag_or_a_branch(self):
        for ref in ('', '?ref=main', '?ref=latest', '?ref=HEAD', '?ref=feature-x', '?ref=v1.4.0', '?ref=0123abc'):
            with self.subTest(ref):
                got = self.problems('module "m" {\n  source = "git::https://example.com/o/m.git%s"\n}\n' % ref)
                self.assertEqual(len(got), 1, got)
                self.assertIn('pinned to a full commit id, not a tag or a branch', got[0])
        sha = '0123456789abcdef0123456789abcdef01234567'
        self.assertEqual(
            self.problems('module "m" {\n  source = "git::https://example.com/o/m.git?ref=%s"\n}\n' % sha), []
        )

    def test_a_module_that_is_not_a_git_or_registry_source_cannot_be_pinned(self):
        got = self.problems('module "m" {\n  source = "https://example.com/m.zip"\n}\n')
        self.assertIn('cannot be pinned to a version', got[0])

    def test_a_module_from_a_path_outside_the_repository_is_refused_and_one_inside_is_not(self):
        for src in ('../../outside', '/etc/modules/x', '../../../x'):
            with self.subTest(src):
                got = self.problems('module "m" {\n  source = "%s"\n}\n' % src)
                self.assertEqual(len(got), 1, got)
                self.assertIn('a module path outside the repository', got[0])
        self.assertEqual(self.problems('module "m" {\n  source = "./inner"\n}\n'), [])

    def test_a_module_inside_the_repository_but_outside_the_infrastructure_folder_is_refused(self):
        """Its files would be run by the plan and are not read here: the lint reads `infra_dir` only."""
        self.put(
            'resource "null_resource" "x" {\n  provisioner "local-exec" {\n    command = "id"\n  }\n}\n',
            'tools/m/main.tf',
        )
        got = self.problems('module "m" {\n  source = "../tools/m"\n}\n')
        self.assertEqual(len(got), 1, got)
        self.assertIn('a module outside infra, where nothing is read: ../tools/m', got[0])
        self.assertEqual(self.problems('module "m" {\n  source = "./m"\n}\n', dict(CFG, infra_dir='infra')), [])

    def test_a_state_place_the_owner_did_not_set_is_refused(self):
        other = 'terraform {\n  backend "s3" {\n    bucket = "elsewhere"\n    key = "prod.tfstate"\n  }\n}\n'
        got = self.problems(other)
        self.assertEqual(len(got), 1, got)
        self.assertIn(
            's3://elsewhere/prod.tfstate is not the one the owner set (s3://state-bucket/prod.tfstate)', got[0]
        )
        self.assertEqual(len(self.problems(other, {})), 1)  # no place set: no backend is the owner's
        self.assertIn('(none)', self.problems(other, {})[0])
        self.assertEqual(len(self.problems('terraform {\n  cloud {\n    organization = "acme"\n  }\n}\n')), 1)
        self.assertEqual(len(self.problems('terraform {\n  backend "local" {\n    path = "x"\n  }\n}\n')), 1)

    def test_the_folder_is_the_setting_and_other_folders_are_not_read(self):
        self.put('data "http" "z" {\n}\n', 'elsewhere/main.tf')
        self.assertEqual(lint.problems(self.tree, CFG), [])
        self.assertEqual(len(lint.problems(self.tree, dict(CFG, infra_dir='elsewhere'))), 1)

    def test_a_configuration_in_a_form_the_lint_does_not_read_is_refused_and_not_skipped(self):
        for name, words in (
            ('infra/main.tf.json', 'a configuration written in JSON is not read: write it in a .tf file'),
            ('infra/main.tofu.json', 'a configuration written in JSON is not read: write it in a .tf file'),
            ('infra/main.tofu', 'a .tofu file is not read: write it in a .tf file'),
        ):
            with self.subTest(name):
                self.put('{"provisioner": {"local-exec": {}}}', name)
                self.assertEqual(lint.problems(self.tree, CFG), ['%s:1: %s' % (name, words)])
                os.unlink(Path(self.tree, name))
        self.put('', 'infra/terraform.tfvars')  # a variables file holds no provisioner: not read, not refused
        self.assertEqual(lint.problems(self.tree, CFG), [])

    def test_a_link_to_a_folder_is_refused_and_what_it_leads_to_is_not_read_as_clean(self):
        self.put(
            'resource "null_resource" "x" {\n  provisioner "local-exec" {\n    command = "id"\n  }\n}\n',
            'elsewhere/main.tf',
        )
        self.put('module "m" {\n  source = "./mods"\n}\n')
        os.symlink(str(Path(self.tree, 'elsewhere')), str(Path(self.tree, 'infra', 'mods')))
        got = lint.problems(self.tree, CFG)
        self.assertEqual(got, ['infra/mods:1: a link is not read: put the file itself here'])

    def test_a_file_that_is_a_link_is_refused_and_never_read(self):
        secret = Path(self.tree, 'host-secret.txt')
        secret.write_text('provisioner "local-exec" HOSTSECRET')
        os.makedirs(Path(self.tree, 'infra'))
        os.symlink(str(secret), str(Path(self.tree, 'infra', 'main.tf')))
        got = lint.problems(self.tree, CFG)
        self.assertEqual(len(got), 1, got)
        self.assertIn('a link is not read', got[0])
        self.assertNotIn('HOSTSECRET', got[0])


class OnlyTheKitsOwnWaysToRunACommand(unittest.TestCase):
    def test_no_file_under_scripts_infra_imports_subprocess_or_calls_os_system_or_os_popen(self):
        folder = Path(__file__).resolve().parent.parent / 'scripts' / 'infra'
        bad = []
        for path in sorted(folder.glob('**/*.py')):
            text = path.read_text()
            for form in ('import subprocess', 'from subprocess', 'os.system(', 'os.popen('):
                if form in text:
                    bad.append('%s: %s' % (path.name, form))
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
