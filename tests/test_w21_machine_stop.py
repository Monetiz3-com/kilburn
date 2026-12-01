"""The checks machine starts test servers around a grade, so stopping it ends them too. Through the
real command (`factory machine`), a real child process, a real terminate signal and a real server."""

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import _paths  # noqa: F401

from helpers import repo_with_origin
from repo_helpers import git_

SCRIPTS = str(Path(_paths.__file__).resolve().parent.parent / 'scripts')
CHILD = r"""
import sys
sys.path.insert(0, %(scripts)r)
import factory
from sfk import mergejob, servers
from sfk.common import git

CFG = {'main': 'main', 'repo': 'o/r', 'tokens': {}, 'kind': 'x'}

def one_pass(gh, cfg, root, out=print):
    sha = git(root, 'rev-parse', 'origin/main').stdout.strip()
    with servers.up(root, CFG, sha, ['db']):  # what the machine does around a grade
        open(%(flag)r, 'w').write('up')
        import time
        time.sleep(300)
    return []

mergejob.machine_once = one_pass
factory.load_config = lambda root: dict(CFG)
factory.kind_problems = lambda cfg: []
factory.merge_gh = lambda cfg, dry=False: None
sys.exit(factory.main(['machine', %(mode)r]))
"""


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


class StoppingTheMachineStopsItsServers(unittest.TestCase):
    def stop(self, mode):
        tmp, root = repo_with_origin()
        out = Path(tempfile.mkdtemp())
        recipe = {
            'start': 'echo $$ > %s/pid; touch %s/up; exec sleep 300' % (out, out),
            'ready': 'test -f %s/up' % out,
            'limit_seconds': 20,
        }
        f = root / '.factory' / 'packs' / 'team' / 'servers' / 'db.json'
        f.parent.mkdir(parents=True)
        f.write_text(json.dumps(recipe))
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'servers')
        git_(root, 'push', '-q', 'origin', 'main')
        git_(root, 'fetch', '-q', 'origin')
        flag = out / 'flag'
        src = CHILD % {'scripts': SCRIPTS, 'flag': str(flag), 'mode': mode}
        env = dict(os.environ, FACTORY_ROOT=str(root))
        child = subprocess.Popen([sys.executable, '-c', src], env=env, cwd=str(root), stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: child.poll() is None and child.kill())
        end = time.monotonic() + 30
        while time.monotonic() < end and not flag.exists():  # waits on the state: the server is up inside the pass
            time.sleep(0.05)
        self.assertTrue(flag.exists(), 'the server never came up')
        pid = int((out / 'pid').read_text())
        self.assertTrue(alive(pid))
        child.send_signal(signal.SIGTERM)
        child.communicate(timeout=30)
        self.assertEqual(child.returncode, 128 + signal.SIGTERM)
        end = time.monotonic() + 10
        while time.monotonic() < end and alive(pid):
            time.sleep(0.05)
        self.assertFalse(alive(pid), 'the server outlived the machine')

    def test_a_terminate_signal_in_one_pass_ends_its_server(self):
        self.stop('--once')

    def test_a_terminate_signal_in_the_loop_ends_its_server(self):
        self.stop('--loop')


if __name__ == '__main__':
    unittest.main()
