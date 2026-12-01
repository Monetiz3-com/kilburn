"""A2 (T12, audit): a wave file on a branch opens no card. The queue reads the wave files from main only: the same file
on a plan branch, or only in the working folder, opens nothing; on main it opens the card."""

import copy
import json
import os
import subprocess
import unittest

from fake import CFG, FakeGitHub
from helpers import ID, repo_with_origin
from sfk import queue

TASK = {
    'id': 'a',
    'title': 'Task a',
    'goal': 'Users can do a.',
    'acceptance': ['a works'],
    'paths': ['src/a/**'],
    'risk': [],
    'depends': [],
}
WAVE = json.dumps({'tasks': [TASK]})


def git(root, *args):
    return subprocess.run(
        ['git', '-C', str(root)] + list(args), env=dict(os.environ, **ID), check=True, capture_output=True
    )


class AWaveFileOnABranchOpensNoCard(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        (self.root / 'docs' / 'plan').mkdir(parents=True)

    def run_queue(self):
        out = []
        queue.run(self.root, self.cfg, self.gh, out=out.append)
        return out

    def test_the_file_on_a_branch_and_not_on_main_opens_no_card_and_on_main_it_does(self):
        git(self.root, 'checkout', '-q', '-b', 'plan/wave-1')
        (self.root / 'docs' / 'plan' / 'w1.json').write_text(WAVE)
        git(self.root, 'add', '-A')
        git(self.root, 'commit', '-q', '-m', 'a plan on its branch')
        git(self.root, 'push', '-q', 'origin', 'plan/wave-1')  # on GitHub, in a pull request, not on main
        git(self.root, 'fetch', '-q', 'origin')
        out = self.run_queue()
        self.assertEqual(self.gh.issues_, {}, out)
        git(self.root, 'push', '-q', 'origin', 'HEAD:main')  # approved and landed: now the queue reads it
        git(self.root, 'fetch', '-q', 'origin')
        self.run_queue()
        self.assertEqual([queue.MARK.search(i['body']).group(1) for i in self.gh.issues_.values()], ['w1/a'])

    def test_the_file_only_in_the_working_folder_opens_no_card(self):
        (self.root / 'docs' / 'plan' / 'w1.json').write_text(WAVE)  # written, not committed, not on main
        self.run_queue()
        self.assertEqual(self.gh.issues_, {})


if __name__ == '__main__':
    unittest.main()
