"""A Mac's terminal lets a program hold 256 files open (Linux: 1024 or more). A pass of the runner with several agents
at once, test servers around a grade and the git steps they start must fit in it: the same tests, run in a process whose
limit is 256, pass."""

import resource
import subprocess
import sys
import unittest
from pathlib import Path

LIMIT = 256
HERE = Path(__file__).resolve().parent
# the passes that hold the most at once: agents started side by side, servers around a grade, git steps in turns
FILES = ['test_agents_follow_work', 'test_servers', 'test_one_git_at_a_time', 'test_children_end_with_their_caller']


def lowered():
    resource.setrlimit(resource.RLIMIT_NOFILE, (LIMIT, LIMIT))


class OpenFilesOfAMac(unittest.TestCase):
    def test_the_passes_that_hold_the_most_files_pass_with_only_256_allowed(self):
        r = subprocess.run(
            [sys.executable, '-m', 'unittest'] + FILES,
            cwd=str(HERE),
            preexec_fn=lowered,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])

    def test_the_limit_is_in_force_in_that_process(self):
        r = subprocess.run(
            [sys.executable, '-c', 'import resource; print(resource.getrlimit(resource.RLIMIT_NOFILE))'],
            preexec_fn=lowered,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.stdout.strip(), '(%d, %d)' % (LIMIT, LIMIT))


if __name__ == '__main__':
    unittest.main()
