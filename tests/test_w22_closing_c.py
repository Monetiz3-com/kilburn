"""A publish GitHub refuses says GitHub's own reason, and for a missing right names the right and the repository."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import firstrun
from test_w22_fs_44 import set_up
from test_wizard import ANSWERS

from fake import FakeGitHub
from helpers import repo_with_origin


class ARefusedPublishSaysWhy(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()

    def refused(self, why):
        builder = FakeGitHub()
        builder.fail('create_pr', why)
        code, lines, _ = set_up(self.root, dict(ANSWERS, publish='y'), builder=builder)
        self.assertEqual(code, 1, lines)
        return [x for x in lines if x.startswith('PROBLEM ')]

    def test_a_refusal_for_lack_of_a_right_gives_githubs_words_and_the_right_and_the_repository(self):
        (problem,) = self.refused('HTTP 403: Resource not allowed for this token')
        self.assertIn('Resource not allowed for this token', problem)  # GitHub's own words
        self.assertIn('set-up needs the right to open pull requests in acme/widgets', problem)

    def test_any_other_refusal_gives_githubs_words_and_no_guess_at_the_cause(self):
        (problem,) = self.refused('HTTP 422: Validation Failed')
        self.assertEqual(problem, 'PROBLEM HTTP 422: Validation Failed')


class TheLogOfWhatGitHubAnswered(unittest.TestCase):
    def log(self, text):
        import tempfile
        from pathlib import Path

        root = Path(tempfile.mkdtemp())
        (root / '.factory' / 'runs').mkdir(parents=True)
        (root / '.factory' / 'runs' / 'github-errors.log').write_text(text)
        return firstrun.stays(root)

    def test_its_first_line_is_said_with_the_name_of_the_file_that_stays(self):
        said = self.log('\n403 Resource not accessible\nsecond line\n')
        self.assertIn('only .factory/runs/github-errors.log stays', said)
        self.assertIn('(its first line: 403 Resource not accessible)', said)
        self.assertNotIn('second line', said)

    def test_a_first_line_that_looks_like_a_secret_is_not_repeated(self):
        token = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        said = self.log('token %s refused\n' % token)
        self.assertNotIn(token, said)
        self.assertNotIn('first line', said)


if __name__ == '__main__':
    unittest.main()
