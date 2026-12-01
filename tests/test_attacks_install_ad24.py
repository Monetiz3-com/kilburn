"""W14 AD24: install and `doctor` say each true thing once, and only when it is true."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import install
from test_install import Install

from sfk.common import FactoryError


class InstallSaysTheTrueThing(Install):
    def test_a_check_that_was_red_before_install_is_named(self):
        self.go(cfg={'project_checks': ['exit 1']})
        said = ' '.join(self.lines)
        self.assertIn('already failing before install', said)
        self.assertIn('exit 1', said)

    def test_a_green_check_is_not_mentioned(self):
        self.go(cfg={'project_checks': ['true']})
        self.assertNotIn('already failing', ' '.join(self.lines))

    def test_the_counts_are_not_printed_when_the_checks_then_refuse_the_install(self):
        cmd = 'test ! -d .claude'  # green before install, red after it writes the skills
        with self.assertRaises(FactoryError):
            self.go(cfg={'project_checks': [cmd]})
        self.assertNotIn('written', ' '.join(self.lines))

    def test_the_counts_are_printed_once_the_checks_pass(self):
        self.go(cfg={'project_checks': ['true']})
        self.assertEqual(len([x for x in self.lines if x.startswith('install ')]), 1)

    def test_doctor_names_skills_that_another_project_put_in_the_shared_folder(self):
        self.go(cfg={'project': 'this-one'})
        for f in self.skill_files():
            body = 'a newer skill for someone else'
            f.write_text(install.stamped(body, 'someone-else').replace(install.__version__, '99.0.0', 1))
        report = []
        install.doctor(self.root, {'project': 'this-one'}, out=report.append)
        self.assertTrue(any('another project' in x for x in report), report)


if __name__ == '__main__':
    unittest.main()
