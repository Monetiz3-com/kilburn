"""The slice of the map an agent gets (`mapslice.section`): its overflow line names the folder the tests are in."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from prompting import mapslice

from helpers import repo_with_origin
from repo_helpers import git_
from sfk.common import DEFAULTS


class Slice(unittest.TestCase):
    def test_more_tests_than_fit_are_counted_under_the_folder_they_are_in_not_the_code_folder(self):
        tmp, root = repo_with_origin()
        files = {'src/billing/ledger.py': 'def post():\n    return 1\n' + '# pad\n' * 5}
        for i in range(14):
            files['tests/billing/test_ledger_%d.py' % i] = (
                'from src.billing import ledger\n\n\ndef test_%d():\n    ledger.post()\n' % i
            )
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'tests')
        git_(root, 'push', '-q', 'origin', 'main')
        git_(root, 'fetch', '-q', 'origin')
        cfg = dict(DEFAULTS, map='on')
        out = mapslice.section(root, cfg, 'T1', 'Paths it may change: `src/billing/`\n', 200)
        self.assertIn('and 4 more tests under tests/billing', out)
        self.assertNotIn('more tests under src/billing', out)


if __name__ == '__main__':
    unittest.main()
