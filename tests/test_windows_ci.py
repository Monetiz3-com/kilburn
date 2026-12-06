"""The Windows run is named and kept to its rules: every file it lists exists and is listed once, the job runs the
runner, a release that carries a Windows change names a green run, and a skip for a Windows reason carries its mark."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import windows

KIT = Path(__file__).resolve().parent.parent


class TheWindowsRun(unittest.TestCase):
    def listed(self):
        return windows.names((KIT / 'tests' / 'windows_files.txt').read_text(encoding='utf-8'))

    def test_every_listed_file_is_there_once(self):
        names = self.listed()
        self.assertTrue(names)
        self.assertEqual(len(names), len(set(names)), 'a file is listed twice')
        for name in names:
            self.assertTrue((KIT / 'tests' / (name + '.py')).is_file(), name)

    def test_the_list_reader_takes_a_comment_and_a_blank_line_for_nothing(self):
        self.assertEqual(windows.names('# a\n\nx # why\n  y\n'), ['x', 'y'])

    def test_the_tally_reads_what_unittest_prints(self):
        self.assertEqual(windows.tally('Ran 12 tests in 1s\n\nFAILED (failures=2, errors=1, skipped=3)'), (12, 3, 3))
        self.assertEqual(windows.tally('Ran 5 tests in 1s\n\nOK (skipped=2)'), (5, 0, 2))
        self.assertEqual(windows.tally('nothing'), (0, 0, 0))

    def test_the_runner_says_ok_for_a_good_file_and_fails_for_one_that_does_not_run(self):
        import contextlib
        import io

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(windows.main(['test_kit_workflows']), 0)
            self.assertEqual(windows.main(['test_a_module_that_is_not_there']), 1)
        self.assertIn('FAILED: test_a_module_that_is_not_there', out.getvalue())
        self.assertIn('1 file(s) failed', out.getvalue())

    def test_the_job_runs_the_runner_on_windows_with_the_two_pythons_by_hand_only(self):
        text = (KIT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
        job = text.split('\n  windows:')[1].split('\n  lint:')[0]
        self.assertIn('runs-on: windows-latest', job)
        self.assertIn('python tests/windows.py', job)
        self.assertIn("python: ['3.9', '3.13']", job)

    def test_a_release_that_carries_a_windows_change_names_a_green_run(self):
        text = ' '.join((KIT / 'docs' / 'PUBLISHING.md').read_text(encoding='utf-8').split())
        self.assertIn('a green run of the `windows` job of `.github/workflows/ci.yml`', text)
        self.assertIn('named in the change note', text)

    def test_a_skip_for_a_windows_reason_has_its_mark_and_none_is_by_a_platform_test_in_the_file(self):
        bare = []
        for name in self.listed():
            text = (KIT / 'tests' / (name + '.py')).read_text(encoding='utf-8')
            for i, line in enumerate(text.splitlines(), 1):
                if re.search(r'skip(?:If|Unless)?\(.*sys\.platform', line) or re.search(
                    r"if sys\.platform == 'win32'", line
                ):
                    bare.append('%s:%d' % (name, i))
        self.assertEqual(bare, [], 'use helpers.posix_only(reason) so the Windows run counts the skip')


if __name__ == '__main__':
    unittest.main()
