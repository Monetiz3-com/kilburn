"""`factory adopt` ends with its caller: a terminate or hangup signal while its gate runs ends the project's commands it
started (a test server, the tests) and removes the work tree it made, as the machine's does. Real children and real
signals, through the command's own branch (`dispatch.run`); each case waits on a state a child wrote, not a time."""

import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from helpers import repo_with_origin
from sfk import common, leftovers

SCRIPTS = str(Path(common.__file__).resolve().parent.parent)
# the caller: `factory adopt`'s branch, with the adoption itself replaced by a stand-in that does what its gate runs do:
# a work tree of main, and a project command whose own process starts a long sleeper and waits for it
CALLER = r"""
import argparse, sys
sys.path.insert(0, %(scripts)r)
from pathlib import Path
from commandline import dispatch
from sfk import common, mergejob
root, flags = Path(%(root)r), Path(%(flags)r)

def standin(root, cfg, gh, builder=None):
    sha = common.git(root, 'rev-parse', 'HEAD').stdout.strip()
    with mergejob.composed(root, sha, sha) as work:
        (flags / 'tree').write_text(str(work))
        common.run(['sh', '-c', 'sleep 300 & echo $! > %(sleeper)s; wait'], cwd=str(work))

dispatch.adopt.run = standin
dispatch.run(
    argparse.Namespace(cmd='adopt'), root, {'repo': 'o/r', 'tokens': {}}, lambda cfg: None, lambda gh: None, None
)
"""


def wait_for(path, owner):
    while not path.exists() or not path.read_text().strip():
        assert owner.poll() is None, 'the caller ended before its child wrote its number'
        subprocess.run(['sleep', '0.02'])
    return path.read_text().strip()


class AdoptEndsWithItsCaller(unittest.TestCase):
    def stop_with(self, num):
        tmp, root = repo_with_origin()
        flags = Path(tempfile.mkdtemp())
        code = CALLER % {'scripts': SCRIPTS, 'root': str(root), 'flags': str(flags), 'sleeper': flags / 'sleeper'}
        caller = subprocess.Popen([sys.executable, '-c', code])
        self.addCleanup(caller.wait)
        self.addCleanup(caller.kill)
        sleeper = int(wait_for(flags / 'sleeper', caller))
        tree = wait_for(flags / 'tree', caller)
        mark = leftovers.start_mark(sleeper)
        self.addCleanup(lambda: os.kill(sleeper, signal.SIGKILL) if leftovers.start_mark(sleeper) == mark else None)
        caller.send_signal(num)
        caller.wait(timeout=120)
        self.assertEqual(caller.returncode, 128 + num)  # it ended as a stopped command does
        while leftovers.start_mark(sleeper) == mark and not self.zombie(sleeper):
            subprocess.run(['sleep', '0.02'])  # the project's command, and what it started, are ended
        self.assertFalse(Path(tree).exists())  # and so is the work tree
        listed = common.git(root, 'worktree', 'list', '--porcelain').stdout
        self.assertNotIn(tree, listed)

    @staticmethod
    def zombie(pid):
        try:
            return Path('/proc/%d/stat' % pid).read_text().rpartition(')')[2].split()[0] == 'Z'
        except OSError:
            return False

    def test_a_terminate_signal_ends_the_gate_runs_commands_and_removes_their_work_tree(self):
        self.stop_with(signal.SIGTERM)

    def test_a_hangup_does_the_same_as_a_closed_terminal_would(self):
        self.stop_with(signal.SIGHUP)


if __name__ == '__main__':
    unittest.main()
