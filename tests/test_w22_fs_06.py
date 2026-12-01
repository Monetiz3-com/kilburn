"""Reads outside the agent's work area are refused, more credential file names are held, and the built-in scan finds
more token shapes: through the real hook entry and the real scan command."""

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PRETOOL = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks' / 'pretool'
FACTORY = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'


def outside_temp():
    """A folder that is under no temp or system folder (a read may always reach those): the owner's home, or the
    folder of these tests."""
    for base in (os.path.expanduser('~'), str(Path(__file__).resolve().parent)):
        if not base.startswith(('/tmp', '/var/tmp', '/private/tmp', '/dev', '/usr', '/etc', '/opt')):
            return base
    raise unittest.SkipTest('this computer has no folder outside the temp folders to try in')


def refusal(r):
    """The words of a refusal: a scope block exits 2 with them on stderr, a security block says them on stdout."""
    return r.stderr if r.returncode == 2 else r.stdout if '"deny"' in r.stdout else ''


class Home:
    """A project root with a worktree, a sibling project and an owner's home holding a shell history."""

    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp(dir=outside_temp()))
        self.root = self.tmp / 'project'
        self.wt = self.root / '.factory' / 'work' / '7'
        self.wt.mkdir(parents=True)
        self.sibling = self.tmp / 'other-project'
        self.sibling.mkdir()
        (self.sibling / 'notes.txt').write_text('the other project\n')
        self.owner = self.tmp / 'owner'
        self.owner.mkdir()
        (self.owner / '.bash_history').write_text('ls\n')
        (self.wt / 'a.txt').write_text('mine\n')
        (self.wt / 'server.pem').write_text('x\n')

    def ask(self, tool, **inp):
        self.turns = getattr(self, 'turns', 0) + 1  # a run of its own for each call: the first refusal parks a run
        turn = self.root / '.factory' / 'runs' / '7' / ('turn-%d' % self.turns)
        env = dict(
            os.environ,
            FACTORY_ROLE='builder',
            FACTORY_WORKTREE=str(self.wt),
            FACTORY_ROOT=str(self.root),
            FACTORY_KIT=str(self.tmp / 'kit'),  # not the checkout these tests run from
            FACTORY_RUN_DIR=str(turn),
            FACTORY_HALT_FILE=str(self.root / '.factory' / 'halt'),
            HOME=str(turn / 'home'),
            TMPDIR=str(self.tmp / 'scratch'),
        )
        call = {'tool_name': tool, 'tool_input': inp, 'cwd': str(self.wt)}
        return subprocess.run(
            [sys.executable, str(PRETOOL)], input=json.dumps(call), capture_output=True, text=True, env=env
        )


class ReadsOutsideTheWorkArea(unittest.TestCase):
    def setUp(self):
        self.h = Home()
        self.addCleanup(shutil.rmtree, str(self.h.tmp), True)

    def test_a_sibling_projects_file_and_the_owners_history_are_refused(self):
        for tool, key, path in (
            ('Read', 'file_path', self.h.sibling / 'notes.txt'),
            ('Read', 'file_path', self.h.owner / '.bash_history'),
            ('Grep', 'path', self.h.sibling),
        ):
            r = self.h.ask(tool, **{key: str(path)})
            self.assertIn('outside this task', refusal(r), (tool, path))
        for cmd in ('cat %s' % (self.h.owner / '.bash_history'), 'head -3 ../../../../other-project/notes.txt'):
            self.assertTrue(refusal(self.h.ask('Bash', command=cmd)), cmd)

    def test_the_work_area_a_temp_file_and_a_system_file_are_allowed(self):
        (self.h.tmp / 'scratch').mkdir()
        (self.h.tmp / 'scratch' / 't.txt').write_text('t')
        for path in (self.h.wt / 'a.txt', self.h.tmp / 'scratch' / 't.txt', '/usr/bin/env', '/etc/hostname'):
            r = self.h.ask('Read', file_path=str(path))
            self.assertEqual(r.returncode, 0, (path, r.stdout, r.stderr))
        self.assertEqual(self.h.ask('Bash', command='cat a.txt').returncode, 0)

    def test_more_credential_file_names_are_held(self):
        for name in ('server.pem', 'tls/private.key', '.pgpass', 'infra/terraform.tfstate', 'my-service-account.json'):
            r = self.h.ask('Read', file_path=str(self.h.wt / name))
            self.assertIn('credential file', refusal(r), name)
        self.assertEqual(self.h.ask('Read', file_path=str(self.h.wt / 'keyboard.md')).returncode, 0)


def shape(*parts):
    """A planted token, joined from parts so that no line of this file holds one whole."""
    return ''.join(parts)


SHAPES = {
    'pypi': shape('pypi', '-', 'Ag1' * 20),
    'authorization token': shape('Authorization: Token ', 'abcdef', '0123456789abcdef'),
    'authorization basic': shape('Authorization: Basic ', base64.b64encode(b'user:password1234567890').decode()),
    'bearer': shape('{"Authorization": "Bearer ', 'eyAb', '12cd34ef56gh78ij"}'),
    'gitlab': shape('glpat', '-', 'a1' * 10),
    'npm': shape('npm', '_', 'a1' * 18),
    'sendgrid': shape('SG', '.', 'a1' * 10, '.', 'b2' * 10),
    'huggingface': shape('hf', '_', 'a1' * 17),
    'legacy key': shape('sk', '-', 'a1' * 20),
    'database url': shape('postgres://app:', 'hunter22', '@db.example/prod'),
    'storage string': shape('DefaultEndpointsProtocol=https;AccountName=a;AccountKey', '=', 'Ab1' * 14, 'A=='),
}
LOOKALIKES = (
    'pypi-install is a package name',
    'Authorization: Bearer <token>',
    'Authorization: Bearer $TOKEN',
    'Authorization: Token abcdefghijklmnopqrstuvwx',
    'postgres://db.example/prod',
)


class MoreTokenShapes(unittest.TestCase):
    def scan(self, text):
        f = Path(tempfile.mkdtemp()) / 'planted.txt'
        f.write_text(text + '\n')
        r = subprocess.run(
            [sys.executable, str(FACTORY), 'scan', str(f)], capture_output=True, text=True, cwd=str(f.parent)
        )
        return r.stdout

    def test_each_added_shape_is_found_and_a_safe_look_alike_is_not(self):
        for name, text in SHAPES.items():
            self.assertIn('1 file(s) with hits', self.scan(text), name)
        for text in LOOKALIKES:
            self.assertIn('0 file(s) with hits', self.scan(text), text)


if __name__ == '__main__':
    unittest.main()
