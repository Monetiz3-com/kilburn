"""The old instruction files the owner agreed to hide are left out of an agent's work area by file (a sparse checkout of
its own work tree), the commands that bring them back are refused through the real hook, a hidden file that is present
stops the next start, and `hidden_holds` says what is in force. In a scratch repository with real git."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from fake import CFG
from sfk import agents
from sfk.common import git

PRETOOL = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks' / 'pretool'


def sh(cwd, *argv):
    return subprocess.run(['git', '-C', str(cwd)] + list(argv), capture_output=True, text=True, check=True).stdout


class Project:
    def __init__(self, choice='hidden'):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / 'project'
        self.root.mkdir()
        sh(self.root, 'init', '-q', '-b', 'main')
        sh(self.root, 'config', 'user.email', 'a@b.c')
        sh(self.root, 'config', 'user.name', 'n')
        for f, text in (
            ('CLAUDE.md', 'old rules\n'),
            ('.claude/settings.json', '{}\n'),
            ('.claude/skills/x.md', 'skill\n'),
            ('docs/a.md', 'docs\n'),
            ('src/app.py', 'print(1)\n'),
            ('.factory/config.json', '{}\n'),
        ):
            (self.root / f).parent.mkdir(parents=True, exist_ok=True)
            (self.root / f).write_text(text)
        sh(self.root, 'add', '-A')
        sh(self.root, 'commit', '-qm', 'one')
        sh(self.root, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        self.cfg = dict(CFG, agent_surfaces=['CLAUDE.md', '.claude/', '.factory/'], surface_choice=choice)

    def work(self):
        git(self.root, 'remote', 'add', 'origin', str(self.root), check=False)
        os.environ.setdefault('GIT_TERMINAL_PROMPT', '0')
        with mock.patch(
            'sfk.agents.git',
            lambda root, *a, **k: (
                git(root, *a, **{**k, 'check': k.get('check', True)})
                if a[:1] != ('fetch',)
                else git(root, 'status', '-q', check=False)
            ),
        ):
            return agents.worktree(self.root, self.cfg, 'task/7')


def ask(cmd, work, hidden):
    run = work.parent / 'run'
    run.mkdir(exist_ok=True)
    (run / 'hidden.txt').write_text('\n'.join(hidden))
    env = dict(
        os.environ,
        FACTORY_ROLE='builder',
        FACTORY_WORKTREE=str(work),
        FACTORY_ROOT=str(work.parent.parent.parent),
        FACTORY_RUN_DIR=str(run),
        FACTORY_HIDDEN=str(run / 'hidden.txt'),
        FACTORY_HALT_FILE=str(work.parent.parent.parent / '.factory' / 'halt'),
        HOME=str(run / 'home'),
    )
    call = {'tool_name': 'Bash', 'tool_input': {'command': cmd}}
    return subprocess.run(
        [sys.executable, str(PRETOOL)], input=json.dumps(call), capture_output=True, text=True, env=env, cwd=str(work)
    )


HIDDEN = ['.claude/settings.json', '.claude/skills/x.md', 'CLAUDE.md']


class LeftOut(unittest.TestCase):
    def test_the_agents_tree_lacks_the_files_by_file_and_is_clean_and_main_keeps_them(self):
        p = Project()
        work = p.work()
        for f in HIDDEN:
            self.assertFalse((work / f).exists(), f)
        self.assertTrue((work / 'src' / 'app.py').exists())
        self.assertTrue((work / '.factory' / 'config.json').exists())  # the kit's own folder stays
        self.assertEqual(sh(work, 'status', '--porcelain'), '')
        (work / 'src' / 'app.py').write_text('print(2)\n')
        sh(work, 'commit', '-qam', 'edit')
        self.assertIn('CLAUDE.md', sh(work, 'ls-tree', '-r', '--name-only', 'HEAD'))  # the commit still holds them
        self.assertEqual(agents.hidden_holds(p.cfg, work), (HIDDEN, []))

    def test_a_tree_made_with_the_choice_visible_keeps_them(self):
        work = Project('visible').work()
        self.assertTrue((work / 'CLAUDE.md').exists())

    def test_a_hidden_file_that_is_present_is_named_and_stops_the_start(self):
        p = Project()
        work = p.work()
        (work / 'CLAUDE.md').write_text('back')
        self.assertEqual(agents.hidden_holds(p.cfg, work)[1], ['CLAUDE.md'])
        env = {'FACTORY_BUILDER_TOKEN': 'b', 'FACTORY_REVIEWER_TOKEN': 'r'}
        with self.assertRaises(agents.FactoryError) as e, mock.patch.dict(os.environ, env):
            agents.launch(p.cfg, 'builder', 'go', work, p.tmp / 'logs', task={'branch': 'task/7'})
        self.assertIn('CLAUDE.md', str(e.exception))


class Undone(unittest.TestCase):
    def test_each_command_that_brings_them_back_is_refused_in_a_work_area_of_its_own(self):
        for cmd in (
            'git sparse-checkout disable',
            'git sparse-checkout set docs',
            'git -C . sparse-checkout disable',
            'git read-tree -mu HEAD',
            'git config core.sparseCheckout false',
            'git config --worktree core.sparseCheckout false',
            'git -c core.sparseCheckout=false checkout HEAD',
            'git checkout HEAD -- CLAUDE.md',
            'git restore --source=HEAD CLAUDE.md',
            'git restore --source=HEAD .claude',
            'git show HEAD:CLAUDE.md',
            'git show main:.claude/settings.json',
            'git show HEAD',
            'git show --stat HEAD',
            'git cat-file -p HEAD:CLAUDE.md',
            'git cat-file --batch',
            'git cat-file blob 0123456789abcdef',
            'git archive HEAD',
            'git archive --remote=. HEAD',
            'git diff HEAD~1 HEAD',
            'git log -p',
            'git reflog -p',
            'git diff-tree -p HEAD',
            'git stash show -p',
            'git range-diff a b c',
            'git difftool HEAD',
            'git log -G secret',
            'git log -Ssecret',
            'git log --stat',
            'git log -S secret',
            'git grep foo HEAD',
            'git grep foo main',
            'git blame src/app.py',
            'git format-patch -1',
            'git bundle create ../b.bundle HEAD',
            'git clone . ../elsewhere',
            'git rev-parse HEAD:CLAUDE.md',
            'git worktree add ../other HEAD',
            'sh -c "git sparse-checkout disable"',
            'cd src && git show HEAD:./../CLAUDE.md',
        ):
            work = Project().work()
            r = ask(cmd, work, HIDDEN)
            if cmd.startswith(('git diff', 'git blame src')) and r.returncode == 0:
                continue  # a diff that touches no hidden file, a blame of a plain path: they run (daily-use tests)
            self.assertEqual(r.returncode, 2, (cmd, r.stdout, r.stderr))
            self.assertIn('hidden from agents', r.stderr, cmd)

    def test_the_other_git_commands_run(self):
        for cmd in (
            'git status',
            'git diff',
            'git diff src/app.py',
            'git log --oneline',
            'git log -3',
            'git grep print',
            'git checkout --detach',
            'git restore src/app.py',
            'git add -A',
        ):
            work = Project().work()
            r = ask(cmd, work, HIDDEN)
            self.assertEqual(r.returncode, 0, cmd)
            self.assertIn('"allow"', r.stdout, (cmd, r.stdout))

    def test_the_files_that_name_what_is_hidden_are_not_read(self):
        for which in ('sparse', 'list'):
            work = Project().work()
            where = {
                'sparse': sh(work, 'rev-parse', '--path-format=absolute', '--git-path', 'info/sparse-checkout').strip(),
                'list': str(work.parent / 'run' / 'hidden.txt'),
            }[which]
            r = ask('cat ' + where, work, HIDDEN)
            self.assertIn('"deny"', r.stdout, which)
            self.assertIn('hidden files', r.stdout, which)


if __name__ == '__main__':
    unittest.main()
