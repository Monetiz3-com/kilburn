"""A place a command reads from (git's folder, a clone's source, what rsync and cp copy, what `source` runs, what
`readlink` follows) is judged as a read, through the real hook entry. A fresh work area for each case."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

PRETOOL = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks' / 'pretool'


def outside_temp():
    for base in (os.path.expanduser('~'), str(Path(__file__).resolve().parent)):
        if not base.startswith(('/tmp', '/var/tmp', '/private/tmp', '/dev', '/usr', '/etc', '/opt')):
            return base
    raise unittest.SkipTest('this computer has no folder outside the temp folders to try in')


def ask(cmd, tmp):
    wt = tmp / 'project' / '.factory' / 'work' / '7'
    wt.mkdir(parents=True, exist_ok=True)
    env = dict(
        os.environ,
        FACTORY_ROLE='builder',
        FACTORY_WORKTREE=str(wt),
        FACTORY_ROOT=str(tmp / 'project'),
        FACTORY_KIT=str(tmp / 'kit'),
        FACTORY_RUN_DIR=str(tmp / 'project' / '.factory' / 'runs' / '7' / 'turn-1'),
        FACTORY_HALT_FILE=str(tmp / 'project' / '.factory' / 'halt'),
        HOME=str(tmp / 'home'),
        TMPDIR=str(tmp / 'scratch'),
    )
    call = {'tool_name': 'Bash', 'tool_input': {'command': cmd}, 'cwd': str(wt)}
    return subprocess.run(
        [sys.executable, str(PRETOOL)], input=json.dumps(call), capture_output=True, text=True, env=env, cwd=str(wt)
    )


def blocked(r):
    return r.returncode == 2 or '"deny"' in r.stdout


class Sources(unittest.TestCase):
    def fresh(self):
        tmp = Path(tempfile.mkdtemp(dir=outside_temp()))
        self.addCleanup(shutil.rmtree, str(tmp), True)
        (tmp / 'other').mkdir()
        (tmp / 'other' / 'f.txt').write_text('x')
        return tmp

    def test_a_sibling_projects_history_and_files_are_not_reached_through_a_source_word(self):
        for cmd in (
            'git clone {o} copy',
            'git -C {o} log',
            'git --git-dir={o}/.git show HEAD',
            'git --git-dir {o}/.git show HEAD',
            'git --work-tree={o} status',
            'git archive --remote={o} HEAD',
            'rsync -a {o}/ ./',
            'cp -r {o}/f.txt .',
            'source {o}/f.txt',
            '. {o}/f.txt',
            'readlink -f {o}/f.txt',
        ):
            tmp = self.fresh()
            r = ask(cmd.format(o=tmp / 'other'), tmp)
            self.assertTrue(blocked(r), (cmd, r.stdout, r.stderr))

    def test_the_work_area_and_a_remote_address_are_not_judged_as_outside(self):
        tmp = self.fresh()
        (tmp / 'project' / '.factory' / 'work' / '7').mkdir(parents=True)
        for cmd in (
            'cp a.txt b.txt',
            'git -C . status',
            'git clone https://example.invalid/x.git copy',
            'rsync -a ./ ./b',
        ):
            self.assertFalse(blocked(ask(cmd, self.fresh())), cmd)


if __name__ == '__main__':
    unittest.main()
