"""An upload's closing checks never pass with the lint unrun: in an upload a computer with no ruff is refused and told
the pinned version to install, and only the non-root pass, whose lint the pass as root of the same upload runs, goes
on. Outside an upload (the checks workflow, whose own job runs the lint) it is said and not refused."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import fast


class TheLintOfAnUpload(unittest.TestCase):
    def test_in_an_upload_no_ruff_is_refused_and_names_the_pinned_version(self):
        with mock.patch.object(fast.shutil, 'which', lambda name: None):
            [(line, refused)] = fast.lint(required=True)
        self.assertTrue(refused, line)
        self.assertIn('pip install ruff==', line)

    def test_outside_an_upload_no_ruff_is_said_and_not_refused(self):
        # the checks workflow runs the lint in a job of its own; its test jobs have no ruff
        with mock.patch.object(fast.shutil, 'which', lambda name: None), mock.patch.dict(fast.os.environ, clear=False):
            fast.os.environ.pop(fast.LINT_REQUIRED, None)
            [(line, refused)] = fast.lint()
        self.assertFalse(refused, line)
        self.assertIn('its own job', line)

    def test_the_upload_says_its_lint_is_required(self):
        import push

        with mock.patch.dict(fast.os.environ, clear=False):
            fast.os.environ.pop(fast.LINT_REQUIRED, None)
            ran = []

            def sh(*a):  # git stands in; the checks fail, so nothing is pushed
                ran.append(a)
                return 1 if 'tests/fast.py' in a else 0

            push.push(sh=sh, name='w', say=lambda *a: None, dirty=lambda: False, oldest=lambda: None, head=lambda: 'x')
            self.assertTrue(any('tests/fast.py' in a for a in ran))  # the upload's checks ran with it set
            self.assertEqual(fast.os.environ.get(fast.LINT_REQUIRED), '1')

    def test_the_non_root_pass_leaves_it_to_the_pass_as_root(self):
        with mock.patch.object(fast.shutil, 'which', lambda name: None):
            [(line, refused)] = fast.lint(elsewhere=True, required=True)
        self.assertFalse(refused, line)
        self.assertIn('the pass as root runs it', line)

    def test_the_pinned_version_is_the_one_the_checks_workflow_installs(self):
        ci = (fast.TESTS.parent / '.github' / 'workflows' / 'ci.yml').read_text()
        self.assertIn('pip install %s' % fast.RUFF, ci)


if __name__ == '__main__':
    unittest.main()
