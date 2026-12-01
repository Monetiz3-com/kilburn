"""Every place the kit makes a checkout of a commit (a `git worktree add`) and then reads or writes in it judges the
tree's links first (`links_out`, the walk by real path), or is named here with the reason it need not: a new maker
that does neither fails this test."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

SFK = Path(__file__).resolve().parent.parent / 'scripts' / 'sfk'
JUDGED = {'mergejob.py': 'composed()', 'queue.py': 'the plan check of a ref', 'learn.py': 'the lessons tree'}
NOT_READ = {
    'release.py': 'runs a command in the checkout; the kit reads nothing of it',
    'servers.py': 'the recipe comes from git objects; the checkout is only the working folder of a server',
    'agents.py': "the checkout is the reviewing agent's own folder, read by the agent, not by the kit",
    'common.py': 'names the command in a comment',
}


class EveryMakerOfATreeJudgesItsLinks(unittest.TestCase):
    def makers(self):
        return sorted(p.name for p in SFK.glob('*.py') if re.search(r"'worktree',\s*'add'", p.read_text()))

    def test_each_maker_is_judged_or_named(self):
        self.assertEqual([m for m in self.makers() if m not in JUDGED and m not in NOT_READ], [])

    def test_a_judged_maker_calls_the_walk(self):
        for name in JUDGED:
            with self.subTest(name):
                self.assertIn('links_out(', (SFK / name).read_text())


if __name__ == '__main__':
    unittest.main()
