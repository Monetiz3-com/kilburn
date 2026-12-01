"""The run's own copy of the tool's sign-in is not for the agent's commands (through the real hook entry), the copy
holds neither a refresh token nor a stored API key, and its parent folder stays private to the runner's user."""

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from sfk import adapters, sandbox

PRETOOL = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks' / 'pretool'
AUTH = {'OPENAI_API_KEY': 'k-1', 'tokens': {'access_token': 'a-1', 'refresh_token': 'r-1', 'id_token': 'i-1'}}


def copy_of(root):
    src = Path(tempfile.mkdtemp())
    (src / 'auth.json').write_text(json.dumps(AUTH))
    return sandbox.signin_copy(root, 'signin', adapters.Codex, folder=str(src))


def ask(call, run_dir, root):
    wt = root / '.factory' / 'work' / '7'
    wt.mkdir(parents=True, exist_ok=True)
    env = dict(
        os.environ,
        FACTORY_ROLE='builder',
        FACTORY_WORKTREE=str(wt),
        FACTORY_ROOT=str(root),
        FACTORY_RUN_DIR=str(run_dir),
        FACTORY_HALT_FILE=str(root / '.factory' / 'halt'),
        HOME=str(run_dir / 'home'),
    )
    return subprocess.run(
        [sys.executable, str(PRETOOL)], input=json.dumps(call), capture_output=True, text=True, env=env, cwd=str(wt)
    )


def blocked(r):
    return r.returncode == 2 or '"deny"' in r.stdout


class OwnCopy(unittest.TestCase):
    def test_the_copy_holds_the_access_token_only_and_its_parent_is_private(self):
        root = Path(tempfile.mkdtemp())
        folder = copy_of(root)
        got = json.loads((folder / 'auth.json').read_text())
        self.assertEqual(got, {'tokens': {'access_token': 'a-1', 'id_token': 'i-1'}})
        self.assertEqual(stat.S_IMODE(os.stat(str(root / '.factory' / 'signin')).st_mode), 0o700)

    def test_a_sign_in_that_holds_only_an_api_key_says_so_at_launch(self):
        src, root = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (src / 'auth.json').write_text(json.dumps({'OPENAI_API_KEY': 'k-1'}))
        with self.assertRaises(sandbox.FactoryError) as e:
            sandbox.signin_copy(root, 'signin', adapters.Codex, folder=str(src))
        self.assertIn('stored API key', str(e.exception))

    def test_the_agents_commands_and_tools_are_refused_its_files(self):
        for tool, inp in (
            ('Read', lambda f: {'file_path': str(f)}),
            ('Bash', lambda f: {'command': 'cat %s' % f}),
            ('Bash', lambda f: {'command': 'cd %s && cat auth.json' % f.parent}),
            ('Grep', lambda f: {'pattern': 'token', 'path': str(f.parent)}),
        ):
            root = Path(tempfile.mkdtemp())  # a run of its own each time: the first refusal parks a run
            run_dir = root / '.factory' / 'runs' / '7' / 'turn-1'
            f = copy_of(run_dir) / 'auth.json'
            r = ask({'tool_name': tool, 'tool_input': inp(f)}, run_dir, root)
            self.assertTrue(blocked(r), (tool, inp(f), r.stdout, r.stderr))

    def test_an_ordinary_file_of_the_run_is_still_read(self):
        root = Path(tempfile.mkdtemp())
        run_dir = root / '.factory' / 'runs' / '7' / 'turn-1'
        (run_dir / 'notes.txt').parent.mkdir(parents=True)
        (run_dir / 'notes.txt').write_text('n')
        self.assertFalse(
            blocked(ask({'tool_name': 'Read', 'tool_input': {'file_path': str(run_dir / 'notes.txt')}}, run_dir, root))
        )


if __name__ == '__main__':
    unittest.main()
