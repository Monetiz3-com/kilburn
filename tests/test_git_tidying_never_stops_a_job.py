"""Newer git tidies a repository in the background after a fetch (`git maintenance run --auto --detach`), and a repack
writes `.git/info/refs`, a listing git keeps for serving over the web. The kit's guard reads every file that steers git,
so a tidy that lands mid-job made it refuse the job. The kit's own git now starts no background tidying, and the
listing is not read as something that steers git; every file that does steer it still is."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import common


def repo():
    root = Path(tempfile.mkdtemp())
    subprocess.run(['git', 'init', '-q', str(root)], check=True)
    return root


class TheGuardAndGitsOwnTidying(unittest.TestCase):
    def test_a_listing_for_web_serving_does_not_count_as_steering_git(self):
        root = repo()
        before = common.git_control(root)
        (root / '.git' / 'info' / 'refs').write_text('0123456789abcdef\trefs/heads/main\n')
        self.assertEqual(common.git_control(root), before)

    def test_every_other_info_file_still_counts(self):  # the control: what steers git is still read
        root = repo()
        before = common.git_control(root)
        for name in ('attributes', 'exclude', 'sparse-checkout', 'grafts'):
            (root / '.git' / 'info' / name).write_text('x\n')
            after = common.git_control(root)
            self.assertNotEqual(after, before, name)
            before = after

    def test_the_kits_own_git_starts_no_background_tidying(self):
        argv, _env = common.safe_git(['git', '-C', '.', 'fetch', '-q', 'origin'])
        pairs = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == '-c']
        self.assertIn('gc.auto=0', pairs)
        self.assertIn('maintenance.auto=false', pairs)


if __name__ == '__main__':
    unittest.main()
